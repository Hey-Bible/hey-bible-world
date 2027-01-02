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

	void ReadClaims(const FJsonObject& Card, TArray<FHbwClaim>& Into)
	{
		for (const TSharedPtr<FJsonValue>& Entry : Card.GetArrayField(TEXT("claims")))
		{
			FHbwClaim& Claim = Into.AddDefaulted_GetRef();
			ReadPosition(*Entry->AsObject(), Claim);
			for (const TSharedPtr<FJsonValue>& Other : Entry->AsObject()->GetArrayField(TEXT("others")))
			{
				ReadPosition(*Other->AsObject(), Claim.Others.AddDefaulted_GetRef());
			}
		}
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
	bLoaded = LoadPlaces(Folder) && LoadMoments(Folder) && Ground.Load(Folder / TEXT("ground.bin")) && LoadTemple(Folder);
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

bool UHbwExplorer::LoadTemple(const FString& Folder)
{
	const TSharedPtr<FJsonObject> Temple = ReadJson(Folder / TEXT("temple.json"));
	if (!Temple)
	{
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>& At = Temple->GetArrayField(TEXT("at"));
	TempleAt = FVector2D(At[0]->AsNumber(), At[1]->AsNumber());
	TempleHalf = ReadPoint(*Temple, TEXT("half"));
	TemplePorticoes = ReadPoint(*Temple, TEXT("porticoes"));
	TemplePlace = Places.IndexOfByPredicate([](const FHbwPlace& Place) { return Place.Id == TEXT("place.jerusalem-temple"); });
	return Ground.LoadTemple(Folder / Temple->GetStringField(TEXT("floor")), FVector(At[0]->AsNumber(), At[1]->AsNumber(), At[2]->AsNumber()));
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
		ReadClaims(Card, Place.Claims);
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

bool UHbwExplorer::LoadMoments(const FString& Folder)
{
	const TSharedPtr<FJsonObject> Cards = ReadJson(Folder / TEXT("moments.json")), Plans = ReadJson(Folder / TEXT("stages.json"));
	if (!Cards || !Plans)
	{
		return false;
	}
	const TSharedPtr<FJsonObject> Stages = Plans->GetObjectField(TEXT("stages"));
	for (const TSharedPtr<FJsonValue>& Value : Cards->GetArrayField(TEXT("moments")))
	{
		const FJsonObject& Card = *Value->AsObject();
		FHbwMoment Moment;
		Moment.Id = Card.GetStringField(TEXT("id"));
		Moment.Name = Card.GetStringField(TEXT("name"));
		Moment.AtPlace = Card.GetStringField(TEXT("place"));
		Moment.Original = Card.GetStringField(TEXT("passages"));
		Moment.Summary = Card.GetStringField(TEXT("summary"));
		ReadClaims(Card, Moment.Claims);
		for (const TSharedPtr<FJsonValue>& Entry : Card.GetArrayField(TEXT("seen")))
		{
			Moment.Events.Add({Entry->AsObject()->GetStringField(TEXT("action")), Entry->AsObject()->GetStringField(TEXT("passages"))});
		}
		for (const TSharedPtr<FJsonValue>& Entry : Card.GetArrayField(TEXT("madeUp")))
		{
			Moment.MadeUp.Add({Entry->AsObject()->GetStringField(TEXT("choice")), Entry->AsObject()->GetStringField(TEXT("reason"))});
		}
		const TSharedPtr<FJsonObject>* Found = nullptr;
		if (!Stages->TryGetObjectField(Moment.Id, Found))
		{
			UE_LOG(LogHbw, Error, TEXT("stages.json does not know %s. Run unreal/Models/moments.py again."), *Moment.Id);
			return false;
		}
		const FJsonObject& Stage = **Found;
		Moment.Level = Stage.GetStringField(TEXT("level"));
		Moment.Floor = Folder / Stage.GetStringField(TEXT("floor"));
		Moment.Crowd = Stage.GetStringField(TEXT("crowd"));
		Moment.bIndoors = Stage.GetBoolField(TEXT("indoors"));
		Moment.At = ReadPoint(Stage, TEXT("stage"));
		Moment.Stage = FVector(Moment.At, Stage.GetArrayField(TEXT("stage"))[2]->AsNumber());
		Moment.Heading = Stage.GetNumberField(TEXT("heading"));
		Moment.Arrive = ReadPoint(Stage, TEXT("arrive"));
		Moment.FaceDeg = Stage.GetNumberField(TEXT("face"));
		Moment.TiltDeg = Stage.GetNumberField(TEXT("up"));
		Moment.Fps = Stage.GetNumberField(TEXT("fps"));
		Moment.Frames = Stage.GetIntegerField(TEXT("frames"));
		for (const auto& Cue : Stage.GetObjectField(TEXT("cues"))->Values)
		{
			TArray<float>& Line = Moment.Cues.Add(FName(FString(Cue.Key)));
			for (const TSharedPtr<FJsonValue>& Number : Cue.Value->AsArray())
			{
				Line.Add(float(Number->AsNumber()));
			}
		}
		Moments.Add(MoveTemp(Moment));
	}
	return true;
}

float FHbwMoment::CueAt(const FName& Name, double Clock) const
{
	const TArray<float>* Line = Cues.Find(Name);
	if (!Line || Line->IsEmpty())
	{
		return 1;
	}
	const double K = FMath::Clamp(Clock * Fps, 0.0, double(Line->Num() - 1));
	const int32 I = FMath::Min(int32(K), Line->Num() - 1);
	return FMath::Lerp((*Line)[I], (*Line)[FMath::Min(I + 1, Line->Num() - 1)], float(K - I));
}

void UHbwExplorer::GoTo(int32 Index)
{
	const bool bWasInMoment = EndMoment();
	const FHbwPlace& Place = Places[Index];
	Visit.Mode = EHbwMode::Walk;
	Visit.At = Place.Arrive;
	Visit.Up = Ground.HeightAt(Visit.At.X, Visit.At.Y);  // the traveller stands up from here; 0 is in the air where land lies below the sea
	Visit.Heading = FMath::RadiansToDegrees(FMath::Atan2(Place.Face.X - Place.Arrive.X, Place.Face.Y - Place.Arrive.Y));
	Visit.Tilt = 2;
	Visit.Haste = 1;
	Visit.Veil = JumpVeilS;
	Visit.Reading = INDEX_NONE;  // an open page would hide the place
	if (bWasInMoment)
	{
		OpenLevel(IsStorybook());
	}
}

bool UHbwExplorer::EndMoment()
{
	const bool bWas = Visit.Moment != INDEX_NONE;
	if (bWas)
	{
		Visit.Reading = INDEX_NONE;  // the page of a scene has buttons that only work in it
	}
	Visit.Moment = INDEX_NONE;
	Visit.bPlaying = false;
	Ground.ClearFloor();
	return bWas;
}

void UHbwExplorer::EnterMoment(int32 Index)
{
	const FHbwMoment& Moment = Moments[Index];
	if (!Ground.LoadFloor(Moment.Floor, Moment.Stage, Moment.Heading, Moment.bIndoors))
	{
		return;
	}
	const bool bHere = Visit.Moment == Index;
	Visit.Moment = Index;
	Visit.Mode = EHbwMode::Walk;
	Visit.At = Moment.Arrive;
	Visit.Up = Ground.HeightAt(Visit.At.X, Visit.At.Y);
	Visit.Heading = Moment.FaceDeg;
	Visit.Tilt = Moment.TiltDeg;
	PlayAgain();
	if (!bHere)
	{
		OpenLevel(IsStorybook());
	}
}

void UHbwExplorer::LeaveMoment()
{
	const FHbwMoment* Moment = Playing();
	if (!Moment)
	{
		return;
	}
	const FString Home = Moment->AtPlace;
	const int32 Index = Places.IndexOfByPredicate([&Home](const FHbwPlace& Place) { return Place.Id == Home; });
	GoTo(FMath::Max(Index, 0));
}

void UHbwExplorer::PlayAgain()
{
	Visit.Haste = 1;
	Visit.Clock = 0;
	Visit.bPlaying = true;
	Visit.Reading = INDEX_NONE;
}

void UHbwExplorer::TogglePlay()
{
	const FHbwMoment* Moment = Playing();
	if (!Moment)
	{
		return;
	}
	if (Visit.Clock >= Moment->LongS())
	{
		PlayAgain();
		return;
	}
	Visit.bPlaying = !Visit.bPlaying;
}

const FHbwMoment* UHbwExplorer::Playing() const
{
	return Moments.IsValidIndex(Visit.Moment) ? &Moments[Visit.Moment] : nullptr;
}

const FHbwPlace& UHbwExplorer::PageAt(int32 Index) const
{
	return Index < Places.Num() ? Places[Index] : Moments[Index - Places.Num()];
}

void UHbwExplorer::SetMode(EHbwMode Mode)
{
	Visit.Mode = Mode;
	Visit.Haste = 1;
}

void UHbwExplorer::FollowRoad(int32 Index)
{
	const bool bWasInMoment = EndMoment();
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
	if (bWasInMoment)
	{
		OpenLevel(IsStorybook());
	}
}

void UHbwExplorer::ToggleReading()
{
	if (Visit.Reading != INDEX_NONE)
	{
		Visit.Reading = INDEX_NONE;
		return;
	}
	double Metres = 0;
	Visit.Reading = Playing() ? Places.Num() + Visit.Moment : Nearest(Metres);
}

bool UHbwExplorer::IsStorybook() const
{
	return GetWorld() && GetWorld()->GetMapName().Contains(TEXT("Storybook"));
}

void UHbwExplorer::SwitchLook()
{
	OpenLevel(!IsStorybook());
}

void UHbwExplorer::OpenLevel(bool bStorybook)
{
	ShowWhileLoading();
	Visit.Veil = LevelVeilS;
	const FHbwMoment* Moment = Playing();
	const FString Level = FString::Printf(TEXT("/Game/%s/%s"), Moment ? *Moment->Level : TEXT("Journey"), bStorybook ? TEXT("Storybook") : TEXT("Realistic"));
	UGameplayStatics::OpenLevel(GetWorld(), FName(Level), true, Options);
}

bool UHbwExplorer::InTemple() const
{
	const FVector2D Off = Visit.At - TempleAt;
	return FMath::Abs(Off.X) < TempleHalf.X && FMath::Abs(Off.Y) < TempleHalf.Y;
}

bool UHbwExplorer::InPortico() const
{
	const FVector2D Off = Visit.At - TempleAt;
	const bool bOpen = FMath::Abs(Off.X) < TempleHalf.X - TemplePorticoes.X && Off.Y < TempleHalf.Y - TemplePorticoes.X && Off.Y > TemplePorticoes.Y - TempleHalf.Y;
	return Visit.Mode == EHbwMode::Walk && InTemple() && !bOpen;
}

int32 UHbwExplorer::Nearest(double& OutMetres) const
{
	if (InTemple())  // the point of the city lies near a corner of the temple
	{
		OutMetres = 0;
		return TemplePlace;
	}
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
