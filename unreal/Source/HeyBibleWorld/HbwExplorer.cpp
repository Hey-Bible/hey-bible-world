#include "HbwExplorer.h"

#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "HeyBibleWorld.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "MoviePlayer.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
	constexpr double LevelVeilS = 3.0;
	constexpr double JumpVeilS = 1.5;
	const TCHAR* Realistic = TEXT("/Game/Journey/Realistic");
	const TCHAR* Storybook = TEXT("/Game/Journey/Storybook");
	const TCHAR* Options = TEXT("game=/Script/HeyBibleWorld.HbwGameMode");

	TSharedPtr<FJsonObject> ReadJson(const FString& Path)
	{
		FString Text;
		TSharedPtr<FJsonObject> Root;
		if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root))
		{
			UE_LOG(LogHbw, Error, TEXT("Cannot read %s. See \"Build the app\" in docs/unreal.md."), *Path);
			return nullptr;
		}
		return Root;
	}

	void ReadPosition(const FJsonObject& From, FHbwPosition& Into)
	{
		Into.Claim = From.GetStringField(TEXT("claim"));
		Into.Confidence = From.GetStringField(TEXT("confidence"));
		From.TryGetStringArrayField(TEXT("sources"), Into.Sources);
	}

	FVector2D ReadPoint(const FJsonObject& From, const TCHAR* Field)
	{
		const TArray<TSharedPtr<FJsonValue>>& Pair = From.GetArrayField(Field);
		return FVector2D(Pair[0]->AsNumber(), Pair[1]->AsNumber());
	}

	void ShowWhileLoading()
	{
		if (!GetMoviePlayer())
		{
			return;
		}
		FLoadingScreenAttributes Screen;
		Screen.MinimumLoadingScreenDisplayTime = 0.5f;
		Screen.bAutoCompleteWhenLoadingCompletes = true;
		Screen.WidgetLoadingScreen = SNew(SOverlay)
			+ SOverlay::Slot()[SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(FLinearColor(FColor(0xF4, 0xEA, 0xD5)))]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(STextBlock).Text(NSLOCTEXT("Hbw", "Loading", "Drawing the land…")).Font(FCoreStyle::GetDefaultFontStyle("Bold", 28)).ColorAndOpacity(FLinearColor(FColor(0x33, 0x24, 0x1F)))
			];
		GetMoviePlayer()->SetupLoadingScreen(Screen);
	}
}

void UHbwExplorer::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const FString Folder = FPaths::ProjectContentDir() / TEXT("Explore");
	bLoaded = LoadPlaces(Folder) && Ground.Load(Folder / TEXT("ground.bin"));
	if (bLoaded && Ground.Roads.Num() != Roads.Num())
	{
		UE_LOG(LogHbw, Error, TEXT("ground.bin and arrivals.json do not belong together. Run unreal/Models/explore.py again."));
		bLoaded = false;
	}
	if (bLoaded)
	{
		GoTo(0);
		Visit.Veil = LevelVeilS;
	}
}

bool UHbwExplorer::LoadPlaces(const FString& Folder)
{
	const TSharedPtr<FJsonObject> Cards = ReadJson(Folder / TEXT("places.json")), Ways = ReadJson(Folder / TEXT("arrivals.json"));
	if (!Cards || !Ways)
	{
		return false;
	}
	const TSharedPtr<FJsonObject> Arrivals = Ways->GetObjectField(TEXT("arrivals"));
	for (const TSharedPtr<FJsonValue>& Value : Cards->GetArrayField(TEXT("places")))
	{
		const FJsonObject& Card = *Value->AsObject();
		FHbwPlace Place;
		Place.Id = Card.GetStringField(TEXT("id"));
		Place.Name = Card.GetStringField(TEXT("name"));
		Place.Original = Card.GetStringField(TEXT("original"));
		Place.Summary = Card.GetStringField(TEXT("summary"));
		Place.At = FVector2D(Card.GetNumberField(TEXT("x")), Card.GetNumberField(TEXT("y")));
		for (const TSharedPtr<FJsonValue>& Entry : Card.GetArrayField(TEXT("claims")))
		{
			FHbwClaim& Claim = Place.Claims.AddDefaulted_GetRef();
			ReadPosition(*Entry->AsObject(), Claim);
			for (const TSharedPtr<FJsonValue>& Other : Entry->AsObject()->GetArrayField(TEXT("others")))
			{
				ReadPosition(*Other->AsObject(), Claim.Others.AddDefaulted_GetRef());
			}
		}
		for (const TSharedPtr<FJsonValue>& Entry : Card.GetArrayField(TEXT("events")))
		{
			Place.Events.Add({Entry->AsObject()->GetStringField(TEXT("name")), Entry->AsObject()->GetStringField(TEXT("passages"))});
		}
		const TSharedPtr<FJsonObject>* Arrival = nullptr;
		if (!Arrivals->TryGetObjectField(Place.Id, Arrival))
		{
			UE_LOG(LogHbw, Error, TEXT("arrivals.json does not know %s. Run unreal/Models/explore.py again."), *Place.Id);
			return false;
		}
		Place.Arrive = ReadPoint(**Arrival, TEXT("at"));
		Place.Face = ReadPoint(**Arrival, TEXT("to"));
		Places.Add(MoveTemp(Place));
	}
	for (const TSharedPtr<FJsonValue>& Value : Ways->GetArrayField(TEXT("roads")))
	{
		Roads.Add({Value->AsObject()->GetStringField(TEXT("name")), Value->AsObject()->GetNumberField(TEXT("km"))});
	}
	return Places.Num() > 0;
}

void UHbwExplorer::GoTo(int32 Index)
{
	const FHbwPlace& Place = Places[Index];
	Visit.Mode = EHbwMode::Walk;
	Visit.At = Place.Arrive;
	Visit.Up = Ground.HeightAt(Visit.At.X, Visit.At.Y);  // the traveller stands up from here; 0 is in the air where land lies below the sea
	Visit.Heading = FMath::RadiansToDegrees(FMath::Atan2(Place.Face.X - Place.Arrive.X, Place.Face.Y - Place.Arrive.Y));
	Visit.Tilt = 2;
	Visit.Haste = 1;
	Visit.Veil = JumpVeilS;
	Visit.Reading = INDEX_NONE;  // an open page would hide the place
}

void UHbwExplorer::SetMode(EHbwMode Mode)
{
	Visit.Mode = Mode;
	Visit.Haste = 1;
}

void UHbwExplorer::FollowRoad(int32 Index)
{
	const TArray<FVector2D>& Road = Ground.Roads[Index];
	// Get on where the road is nearest. At its end, start again from Nazareth.
	int32 Best = 0;
	for (int32 K = 1; K < Road.Num(); ++K)
	{
		if (FVector2D::DistSquared(Road[K], Visit.At) < FVector2D::DistSquared(Road[Best], Visit.At))
		{
			Best = K;
		}
	}
	Best = Best > Road.Num() - 20 ? 0 : Best;
	if (FVector2D::Distance(Road[Best], Visit.At) > FarM)
	{
		Visit.Veil = JumpVeilS;
	}
	Visit.Road = Index;
	Visit.AlongRoadM = Best * FVector2D::Distance(Road[0], Road[1]);
	Visit.Mode = EHbwMode::Road;
	Visit.Haste = 1;
}

void UHbwExplorer::ToggleReading()
{
	double Metres = 0;
	Visit.Reading = Visit.Reading == INDEX_NONE ? Nearest(Metres) : INDEX_NONE;
}

bool UHbwExplorer::IsStorybook() const
{
	return GetWorld() && GetWorld()->GetMapName().Contains(TEXT("Storybook"));
}

void UHbwExplorer::SwitchLook()
{
	ShowWhileLoading();
	Visit.Veil = LevelVeilS;
	UGameplayStatics::OpenLevel(GetWorld(), IsStorybook() ? Realistic : Storybook, true, Options);
}

int32 UHbwExplorer::Nearest(double& OutMetres) const
{
	int32 Best = INDEX_NONE;
	OutMetres = TNumericLimits<double>::Max();
	for (int32 K = 0; K < Places.Num(); ++K)
	{
		const double Away = FVector2D::Distance(Places[K].At, Visit.At);
		if (Away < OutMetres)
		{
			Best = K;
			OutMetres = Away;
		}
	}
	return Best;
}
