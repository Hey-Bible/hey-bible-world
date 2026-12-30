#include "HbwCrowd.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HbwExplorer.h"
#include "HeyBibleWorld.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	constexpr int32 NumbersEach = 8;  // where in the loop, rounds a second, and two dyes: crowd.py in unreal/Scripts reads them
	constexpr double WakeM = 1500;  // from further away nobody sees them walk
	constexpr double SeenM = 700;
	constexpr double BendM = 120;  // further away than this they glide in their rest shape

	TArray<double> ReadNumbers(const FJsonObject& From, const TCHAR* Field)
	{
		TArray<double> Out;
		for (const TSharedPtr<FJsonValue>& Value : From.GetArrayField(Field))
		{
			Out.Add(Value->AsNumber());
		}
		return Out;
	}
}

AHbwCrowd::AHbwCrowd()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AHbwCrowd::BeginPlay()
{
	Super::BeginPlay();
	Explorer = GetGameInstance()->GetSubsystem<UHbwExplorer>();
	Began = Explorer->CrowdSeconds;
	if (!Load(FPaths::ProjectContentDir() / TEXT("Explore") / FString::Printf(TEXT("crowd_%s.json"), *Place)))
	{
		SetActorTickEnabled(false);
		return;
	}
	const FString Look = Explorer->IsStorybook() ? TEXT("Story") : TEXT("Real");
	for (TPair<FString, FTroop>& Entry : Troops)
	{
		const FString Path = FString::Printf(TEXT("/Game/Crowd/%s/%s.%s"), *Look, *Entry.Key, *Entry.Key);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
		if (!Mesh)
		{
			UE_LOG(LogHbw, Error, TEXT("%s is missing. Run unreal/Scripts/crowd.py."), *Path);
			continue;
		}
		FTroop& Troop = Entry.Value;
		UInstancedStaticMeshComponent* Body = NewObject<UInstancedStaticMeshComponent>(this);
		Body->SetMobility(EComponentMobility::Movable);
		Body->SetStaticMesh(Mesh);
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetupAttachment(RootComponent);
		Body->SetHasPerInstancePrevTransforms(!Troop.Walkers.IsEmpty());
		Body->SetNumCustomDataFloats(NumbersEach);
		Body->SetCullDistances(0, SeenM * 100);
		Body->WorldPositionOffsetDisableDistance = BendM * 100;
		Body->bAffectDynamicIndirectLighting = false;
		Body->bAffectDistanceFieldLighting = false;
		Body->RegisterComponent();
		Body->AddInstances(Troop.Places, false, true, false);
		for (int32 K = 0; K < Troop.Places.Num(); ++K)
		{
			Body->SetCustomData(K, MakeArrayView(&Troop.Numbers[K * NumbersEach], NumbersEach), false);
		}
		Body->MarkRenderStateDirty();
		Troop.Before = Troop.Places;
		Bodies.Add(Body);
		Names.Add(Entry.Key);
	}
	Tell();
	UE_LOG(LogHbw, Display, TEXT("The crowd of %s has %d members, with %d recordings."), *Place, Explorer->Ground.Crowds[Place].Standing.Num() + Explorer->Ground.Crowds[Place].Walking.Num(), Bodies.Num());
}

void AHbwCrowd::EndPlay(const EEndPlayReason::Type Why)
{
	if (Explorer)
	{
		Explorer->CrowdSeconds = Began + GetWorld()->GetTimeSeconds();
		Explorer->Ground.Crowds.Remove(Place);
	}
	Super::EndPlay(Why);
}

bool AHbwCrowd::Load(const FString& Path)
{
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root))
	{
		UE_LOG(LogHbw, Error, TEXT("Cannot read %s. Run unreal/Models/crowd.py and villagers.py."), *Path);
		return false;
	}
	const TArray<double> At = ReadNumbers(*Root, TEXT("at"));
	Middle = FVector(At[0], At[1], At[2]);
	bOnLand = Root->GetBoolField(TEXT("on_land"));
	Strikes = ReadNumbers(*Root, TEXT("strikes"));
	for (const TSharedPtr<FJsonValue>& Value : Root->GetArrayField(TEXT("rounds")))
	{
		const FJsonObject& From = *Value->AsObject();
		FRound& Round = Rounds.AddDefaulted_GetRef();
		Round.Long = From.GetNumberField(TEXT("long"));
		Round.Speed = From.GetNumberField(TEXT("speed"));
		Round.Up = From.GetNumberField(TEXT("up"));
		for (const TSharedPtr<FJsonValue>& Point : From.GetArrayField(TEXT("points")))
		{
			Round.Points.Emplace(Point->AsArray()[0]->AsNumber(), Point->AsArray()[1]->AsNumber());
		}
	}
	for (const TSharedPtr<FJsonValue>& Person : Root->GetArrayField(TEXT("people")))
	{
		ReadPerson(*Person->AsObject(), *Root);
	}
	return true;
}

/** A body looks along its own y. The map has north up, and Unreal has y to the south. */
static FTransform Placed(const FVector& Metres, double LooksDeg, double Size)
{
	return FTransform(FRotator(0, LooksDeg + 180, 0), FVector(Metres.X, -Metres.Y, Metres.Z) * 100, FVector(Size));
}

void AHbwCrowd::ReadPerson(const FJsonObject& Person, const FJsonObject& Root)
{
	const FString Model = Person.GetStringField(TEXT("model"));
	const FJsonObject& Recording = *Root.GetObjectField(TEXT("models"))->GetObjectField(Model);
	FTroop& Troop = Troops.FindOrAdd(Model);
	Troop.Wide = Recording.GetNumberField(TEXT("wide"));
	const double Size = Person.GetNumberField(TEXT("size"));
	double Rate = 1 / Recording.GetNumberField(TEXT("seconds"));
	if (Person.HasField(TEXT("round")))
	{
		FWalker Walker;
		Walker.Round = Person.GetIntegerField(TEXT("round"));
		Walker.Along = Person.GetNumberField(TEXT("along"));
		Walker.Aside = Person.GetNumberField(TEXT("aside"));
		Walker.Size = Size;
		Rate = Rounds[Walker.Round].Speed / (Recording.GetNumberField(TEXT("stride")) * Size);  // or their feet would slide
		Walker.Phase = Person.GetNumberField(TEXT("phase"));
		Walker.Rate = Rate;
		Troop.Walkers.Add(Walker);
		Troop.Places.Add(PlaceOf(Walker, Began));
	}
	else
	{
		const TArray<double> At = ReadNumbers(Person, TEXT("at"));
		Troop.Places.Add(Placed(OnGround(FVector2D(At[0], At[1]), At[2]), Person.GetNumberField(TEXT("looks")), Size));
	}
	Troop.Numbers.Append({float(Person.GetNumberField(TEXT("phase"))), float(Rate)});
	for (const TCHAR* Part : {TEXT("robe"), TEXT("wrap")})
	{
		const FJsonObject& Dye = *Root.GetObjectField(TEXT("dyes"))->GetObjectField(Person.GetStringField(Part));
		for (const double Channel : ReadNumbers(Dye, Explorer->IsStorybook() ? TEXT("story") : TEXT("real")))
		{
			Troop.Numbers.Add(float(Channel));
		}
	}
}

FVector AHbwCrowd::OnGround(const FVector2D& Spot, double Up) const
{
	const FVector At = Middle + FVector(Spot, Up);
	return bOnLand ? FVector(At.X, At.Y, Explorer->Ground.HeightAt(At.X, At.Y) + Up) : At;
}

FTransform AHbwCrowd::PlaceOf(const FWalker& Walker, double Now) const
{
	const FRound& Round = Rounds[Walker.Round];
	const int32 Count = Round.Points.Num();
	const auto At = [&Round, Count](double Along)
	{
		const double K = FMath::Frac(Along / Round.Long) * Count;
		const int32 I = FMath::FloorToInt32(K);
		return FMath::Lerp(Round.Points[I % Count], Round.Points[(I + 1) % Count], K - I);
	};
	const double Along = Walker.Along + Round.Speed * Now;
	const FVector2D Way = (At(Along + 0.8) - At(Along - 0.8)).GetSafeNormal();  // over more than a point, so that they turn softly
	const FVector2D Spot = At(Along) + FVector2D(-Way.Y, Way.X) * Walker.Aside;
	return Placed(OnGround(Spot, Round.Up), FMath::RadiansToDegrees(FMath::Atan2(Way.X, Way.Y)), Walker.Size);
}

void AHbwCrowd::Tick(float Seconds)
{
	Super::Tick(Seconds);
	if (FVector2D::Distance(Explorer->Visit.At, FVector2D(Middle)) > WakeM)
	{
		return;
	}
	const double Now = Began + GetWorld()->GetTimeSeconds();
	for (int32 K = 0; K < Bodies.Num(); ++K)
	{
		FTroop& Troop = Troops[Names[K]];
		if (Troop.Walkers.IsEmpty())
		{
			continue;
		}
		Swap(Troop.Before, Troop.Places);
		for (int32 W = 0; W < Troop.Walkers.Num(); ++W)
		{
			Troop.Places[W] = PlaceOf(Troop.Walkers[W], Now);
			const FVector At = Troop.Places[W].GetLocation() / 100 * FVector(1, -1, 1);
			if (FVector::DistSquared(At, FVector(Explorer->Visit.At, Explorer->Visit.Up)) < FMath::Square(UHbwExplorer::HearStepsM) && Steps(Troop.Walkers[W], Seconds))
			{
				Explorer->Footfalls.Add(At);
			}
		}
		Bodies[K]->BatchUpdateInstancesTransforms(0, Troop.Places, Troop.Before, true, true, false);
	}
	Tell();
}

bool AHbwCrowd::Steps(const FWalker& Walker, double Seconds) const
{
	// The material plays the loop by the level's own clock: see crowd_moves.hlsl.
	const double Now = GetWorld()->GetTimeSeconds() * Walker.Rate + Walker.Phase, Before = Now - Seconds * Walker.Rate;
	return Strikes.ContainsByPredicate([Now, Before](double Strike) { return FMath::FloorToDouble(Now - Strike) > FMath::FloorToDouble(Before - Strike); });
}

/** Says where everybody is, so that the visitor walks around them. */
void AHbwCrowd::Tell()
{
	FHbwGround::FCrowd& Crowd = Explorer->Ground.Crowds.FindOrAdd(Place);
	Crowd.Standing.Reset();
	Crowd.Walking.Reset();
	for (const FString& Name : Names)
	{
		const FTroop& Troop = Troops[Name];
		for (int32 K = 0; K < Troop.Places.Num(); ++K)
		{
			const FVector At = Troop.Places[K].GetLocation() / 100;
			(K < Troop.Walkers.Num() ? Crowd.Walking : Crowd.Standing).Emplace(At.X, -At.Y, Troop.Wide);
		}
	}
}
