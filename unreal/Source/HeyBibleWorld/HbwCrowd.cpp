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
	constexpr int32 NumbersEach = 14;  // where in the loop, rounds a second, two dyes, and then, each now and one frame ago, how far the head is turned, how friendly the face is, and how far the eyes are turned: crowd.py in unreal/Scripts reads them
	constexpr double WakeM = 1500;  // from further away nobody sees them walk
	constexpr double SeenM = 700;
	constexpr double BendM = 120;  // further away than this they glide in their rest shape

	constexpr int32 LookNumber = 8, WarmNumber = 10, GazeNumber = 12;
	constexpr double NoticeM = 4.5;  // somebody who comes this close is noticed
	constexpr double StoreyM = 2.5;  // but not from the roof
	constexpr float WidestTurn = 0.79f;  // radians: 45 degrees. Further round, the clothes on the shoulders tear
	constexpr float SeenTurn = 1.75f;  // what is further round than this is behind them
	constexpr float HeardTurn = 2.45f;  // but a voice from there still turns a head, as far as it goes
	constexpr float TurnS = 0.45f, WarmS = 0.5f, GazeS = 0.12f;  // in which a head turns, a smile comes, and eyes turn: they are there first
	constexpr float WidestGaze = 0.42f;  // radians: about 24 degrees
	// Seconds until somebody notices the visitor, how long they look, and how long they then go on with what they do. Nobody stares.
	constexpr float NoticesS[] = {0.2f, 1.4f}, LooksS[] = {1.8f, 3.6f}, RestsS[] = {7.0f, 16.0f};
	constexpr float HearsS = 1.2f;  // within which all have turned to somebody who speaks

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
	Chance.Initialize(GetTypeHash(Place));
	for (const TSharedPtr<FJsonValue>& Value : Root->GetArrayField(TEXT("calls")))
	{
		const FJsonObject& From = *Value->AsObject();
		const TArray<double> Spot = ReadNumbers(From, TEXT("at"));
		Calls.Add({FVector2D(Middle) + FVector2D(Spot[0], Spot[1]), From.GetNumberField(TEXT("from")), From.GetNumberField(TEXT("to")), From.GetNumberField(TEXT("within"))});
	}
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
	Troop.Numbers.Append({0, 0, 0, 0, 0, 0});
	if (Recording.GetBoolField(TEXT("notices")))
	{
		Troop.Heads.AddDefaulted();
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
		Notice(Troop, *Bodies[K], Seconds);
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

bool AHbwCrowd::Reaches(const FTransform& Stands, const FVector2D& Spot, float Widest, float& OutTurn)
{
	const FVector2D To = FVector2D(Spot.X, -Spot.Y) * 100 - FVector2D(Stands.GetLocation());
	const double Ahead = Stands.Rotator().Yaw + 90;  // a body looks along its own y
	OutTurn = float(FMath::DegreesToRadians(FMath::FindDeltaAngleDegrees(Ahead, FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X)))));
	return FMath::Abs(OutTurn) < Widest;
}

bool AHbwCrowd::Glances(FHead& Head, const FVector2D& At, double Up, float Seconds)
{
	const FHbwVisit& Visit = Explorer->Visit;
	const bool bNear = FVector2D::DistSquared(At, Visit.At) < FMath::Square(NoticeM) && FMath::Abs(Visit.Up - Up) < StoreyM;
	if (!bNear)
	{
		Head.bNear = Head.bLooks = false;
		return false;
	}
	if (!Head.bNear)
	{
		Head.bNear = true;
		Head.Wait = Chance.FRandRange(NoticesS[0], NoticesS[1]);
	}
	Head.Wait -= Seconds;
	if (Head.Wait <= 0)
	{
		Head.bLooks = !Head.bLooks;
		Head.Wait = Head.bLooks ? Chance.FRandRange(LooksS[0], LooksS[1]) : Chance.FRandRange(RestsS[0], RestsS[1]);
	}
	return Head.bLooks;
}

const AHbwCrowd::FCall* AHbwCrowd::Heard(const FVector2D& At, int32 Who) const
{
	const double Late = HearsS * FMath::Frac(Who * 0.618);  // not all at once
	return Calls.FindByPredicate([this, &At, Late](const FCall& Call)
	{
		const double Clock = Explorer->Visit.Clock - Late;
		return Clock > Call.From && Clock < Call.To && FVector2D::DistSquared(At, Call.At) < FMath::Square(Call.Within);
	});
}

void AHbwCrowd::Ease(UInstancedStaticMeshComponent& Body, int32 Who, int32 Number, FEased& Value, float Wanted, float Over, float Seconds)
{
	if (FMath::Abs(Wanted - Value.Now) < 0.002f && FMath::Abs(Value.Pace) < 0.002f)
	{
		if (Value.bMoves)
		{
			Value.bMoves = false;
			Body.SetCustomDataValue(Who, Number + 1, Value.Now, true);
		}
		return;
	}
	Value.bMoves = true;
	Body.SetCustomDataValue(Who, Number + 1, Value.Now, false);  // what it was: without this a turning face smears
	FMath::CriticallyDampedSmoothing(Value.Now, Value.Pace, Wanted, 0.0f, Seconds, Over);
	Body.SetCustomDataValue(Who, Number, Value.Now, true);
}

void AHbwCrowd::Notice(FTroop& Troop, UInstancedStaticMeshComponent& Body, float Seconds)
{
	const FHbwMoment* Moment = Explorer->Playing();
	const bool bOver = Moment && Explorer->Visit.Clock >= Moment->LongS();  // the last call never ends, so from then on the visitor comes first
	for (int32 K = 0; K < Troop.Heads.Num(); ++K)
	{
		FHead& Head = Troop.Heads[K];
		const FTransform& Stands = Troop.Places[K];
		const FVector At = Stands.GetLocation() / 100 * FVector(1, -1, 1);
		const bool bGlances = Glances(Head, FVector2D(At), At.Z + 1.6, Seconds);
		const FCall* Call = Heard(FVector2D(At), K);
		float Turn = 0;
		const auto Hears = [&] { return Call && Reaches(Stands, Call->At, HeardTurn, Turn); };
		const auto Sees = [&] { return bGlances && Reaches(Stands, Explorer->Visit.At, SeenTurn, Turn); };
		const bool bTurns = bOver ? Sees() || Hears() : Hears() || Sees();
		Ease(Body, K, LookNumber, Head.Look, bTurns ? FMath::Clamp(Turn, -WidestTurn, WidestTurn) : 0, TurnS, Seconds);
		Ease(Body, K, WarmNumber, Head.Warm, bTurns ? 1 : 0, WarmS, Seconds);
		Ease(Body, K, GazeNumber, Head.Gaze, bTurns ? FMath::Clamp(Turn - Head.Look.Now, -WidestGaze, WidestGaze) : 0, GazeS, Seconds);
	}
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
