#include "HbwSound.h"

#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "HbwExplorer.h"
#include "HeyBibleWorld.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

namespace
{
	constexpr double Whole = 4.5;  // how much louder everything is than sounds.py says: a group that talks nearby is then about -23 LUFS
	constexpr double Silent = 0.002;  // below this a voice is stopped, and starts again when the visitor comes back
	constexpr double SoftS = 0.35;  // in which a loudness follows the visitor
	constexpr double ComesS = 1.5;  // in which all sound comes up or goes
	constexpr double PaceM = 0.75;  // between two steps of the visitor
	constexpr double QuickestS = 0.27;  // nobody takes more steps than this, however fast the visitor goes
	constexpr double JumpM = 3;  // further than this in one frame is no step
	constexpr double OwnStepLoud = 0.13, StepLoud = 0.30, StepFullM = 1.5;
	constexpr double EyesM = 1.65;

	/** Metres on the map to centimetres in Unreal, which has y to the south. */
	FVector Placed(const FVector& Metres)
	{
		return FVector(Metres.X, -Metres.Y, Metres.Z) * 100;
	}

	/** One of so many, and never the same twice in a row. */
	int32 Another(int32 Last, int32 Count)
	{
		return (Last + FMath::RandRange(1, FMath::Max(1, Count - 1))) % Count;
	}

	/** 1 up to `Full` metres, 0 from `Gone` on, and faster at first in between, as sound does. */
	double Fall(double Metres, double Full, double Gone)
	{
		return FMath::Square(1 - FMath::Clamp((Metres - Full) / FMath::Max(Gone - Full, 0.01), 0.0, 1.0));
	}
}

AHbwSound::AHbwSound()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;  // after the crowd has said who took a step
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AHbwSound::BeginPlay()
{
	Super::BeginPlay();
	Explorer = GetGameInstance()->GetSubsystem<UHbwExplorer>();
	Explorer->Footfalls.Reset();
	LastAt = Explorer->Visit.At;
	FromASpot = NewObject<USoundAttenuation>(this);
	FromASpot->Attenuation.bAttenuate = false;  // LoudnessOf does that
	FromASpot->Attenuation.bSpatialize = true;
	if (!Explorer->bLoaded || !Load(FPaths::ProjectContentDir() / TEXT("Explore/sounds.json")))
	{
		SetActorTickEnabled(false);
		return;
	}
	UE_LOG(LogHbw, Display, TEXT("There are %d sounds here."), Sources.Num());
}

bool AHbwSound::Load(const FString& Path)
{
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root))
	{
		UE_LOG(LogHbw, Error, TEXT("Cannot read %s. Run unreal/Models/sounds.py."), *Path);
		return false;
	}
	const FHbwMoment* Moment = Explorer->Playing();
	const FString Scene = Moment ? Moment->Id : FString();
	// The people of the land are not there while a scene plays, and those of a scene are only there.
	const auto Belongs = [&Scene](const FJsonObject& From)
	{
		FString Of;
		From.TryGetStringField(TEXT("scene"), Of);
		return Of == Scene;
	};
	for (const TSharedPtr<FJsonValue>& Bed : Root->GetArrayField(TEXT("beds")))
	{
		if (Belongs(*Bed->AsObject()))
		{
			ReadSource(*Bed->AsObject(), false);
		}
	}
	for (const TCHAR* Kind : {TEXT("earth"), TEXT("stone")})
	{
		for (const TSharedPtr<FJsonValue>& Name : Root->GetObjectField(TEXT("steps"))->GetArrayField(Kind))
		{
			if (USoundBase* Sound = Find(Name->AsString()))
			{
				(FCString::Strcmp(Kind, TEXT("stone")) == 0 ? StoneSteps : EarthSteps).Add(Sound);
			}
		}
	}
	for (const TSharedPtr<FJsonValue>& Spot : Root->GetArrayField(TEXT("spots")))
	{
		if (Belongs(*Spot->AsObject()))
		{
			ReadSource(*Spot->AsObject(), true);
		}
	}
	return true;
}

USoundBase* AHbwSound::Find(const FString& Name)
{
	const FString Path = FString::Printf(TEXT("/Game/Sound/%s.%s"), *Name, *Name);
	USoundBase* Sound = LoadObject<USoundBase>(nullptr, *Path);
	if (!Sound)
	{
		UE_LOG(LogHbw, Error, TEXT("%s is missing. Run unreal/Scripts/sound.py."), *Path);
		return nullptr;
	}
	Kept.AddUnique(Sound);
	return Sound;
}

void AHbwSound::ReadSource(const FJsonObject& From, bool bSpot)
{
	FSource Source;
	TArray<FString> Names;
	if (!From.TryGetStringArrayField(TEXT("sounds"), Names))
	{
		Names.Add(From.GetStringField(TEXT("sound")));
	}
	for (const FString& Name : Names)
	{
		if (USoundBase* Sound = Find(Name))
		{
			Source.Sounds.Add(Sound);
		}
	}
	if (Source.Sounds.IsEmpty())
	{
		return;
	}
	Source.bSpot = bSpot;
	Source.Loud = From.GetNumberField(TEXT("loud"));
	From.TryGetNumberField(TEXT("high"), Source.High);
	Source.bEverywhere = !From.HasField(TEXT("at"));
	if (!Source.bEverywhere)
	{
		const TArray<TSharedPtr<FJsonValue>>& At = From.GetArrayField(TEXT("at"));
		Source.At = FVector(At[0]->AsNumber(), At[1]->AsNumber(), 0);
		Source.Full = From.GetNumberField(TEXT("full"));
		Source.Gone = From.GetNumberField(TEXT("gone"));
	}
	if (bSpot)
	{
		Source.At.Z = From.GetNumberField(TEXT("up")) + (From.GetBoolField(TEXT("on_land")) ? Explorer->Ground.HeightAt(Source.At.X, Source.At.Y) : 0);
	}
	const TArray<TSharedPtr<FJsonValue>>* Pause = nullptr;
	if (From.TryGetArrayField(TEXT("pause"), Pause))
	{
		Source.Pause = FVector2D((*Pause)[0]->AsNumber(), (*Pause)[1]->AsNumber());
		Source.Wait = FMath::FRandRange(0.0, Source.Pause.X);
	}
	UAudioComponent* Voice = NewObject<UAudioComponent>(this);
	Voice->bAutoActivate = false;
	Voice->bAutoDestroy = false;
	Voice->bAllowSpatialization = bSpot;
	Voice->AttenuationSettings = bSpot ? FromASpot : nullptr;
	Voice->SetupAttachment(RootComponent);
	Voice->RegisterComponent();
	Voice->SetWorldLocation(Placed(Source.At));
	Source.Voice = Voice;
	Kept.Add(Voice);
	Sources.Add(MoveTemp(Source));
}

FVector AHbwSound::Ears() const
{
	return FVector(Explorer->Visit.At, Explorer->Visit.Up);
}

double AHbwSound::LoudnessOf(const FSource& Source) const
{
	const FVector At = Ears();
	double Loud = Source.Loud;
	if (Source.High > 0)
	{
		Loud *= Fall(At.Z - EyesM - Explorer->Ground.HeightAt(At.X, At.Y), 2, Source.High);
	}
	if (Source.bEverywhere)
	{
		return Loud;
	}
	return Loud * Fall(Source.bSpot ? FVector::Dist(At, Source.At) : FVector2D::Distance(FVector2D(At), FVector2D(Source.At)), Source.Full, Source.Gone);
}

void AHbwSound::Tick(float Seconds)
{
	Super::Tick(Seconds);
	const bool bHeard = !Explorer->bQuiet && Explorer->Visit.Veil <= 0;
	Master = FMath::Clamp(Master + (bHeard ? Seconds : -Seconds * 4) / ComesS, 0.0, 1.0);
	for (FSource& Source : Sources)
	{
		Play(Source, Seconds);
	}
	Walk(Seconds);
	for (const FVector& At : Explorer->Footfalls)
	{
		Step(At, StepLoud * Fall(FVector::Dist(Ears(), At + FVector(0, 0, EyesM)), StepFullM, UHbwExplorer::HearStepsM));
	}
	Explorer->Footfalls.Reset();
}

void AHbwSound::Play(FSource& Source, double Seconds)
{
	const double Wanted = LoudnessOf(Source) * Master;
	Source.Volume = FMath::Lerp(Source.Volume, Wanted, 1 - FMath::Exp(-Seconds / SoftS));
	Source.Wait -= Seconds;
	const bool bPlays = Source.Voice->IsPlaying();
	if (bPlays && Source.Volume < Silent)
	{
		Source.Voice->Stop();
		return;
	}
	if (bPlays)
	{
		Source.Voice->SetVolumeMultiplier(float(Source.Volume * Whole));
		return;
	}
	const bool bLoop = Source.Pause.X <= 0;
	if (Source.Volume < Silent || (!bLoop && Source.Wait > 0))
	{
		return;
	}
	Source.Last = Another(Source.Last, Source.Sounds.Num());
	USoundBase* Sound = Source.Sounds[Source.Last];
	Source.Voice->SetSound(Sound);
	Source.Voice->SetVolumeMultiplier(float(Source.Volume * Whole));
	const USoundWave* Wave = Cast<USoundWave>(Sound);
	const double Long = Wave ? Wave->Duration : 0;
	Source.Voice->Play(bLoop ? float(FMath::FRandRange(0.0, Long * 0.9)) : 0.0f);  // or groups that share a sound would say the same at once
	Source.Wait = Long + FMath::FRandRange(Source.Pause.X, Source.Pause.Y);
}

/** The visitor's own steps. */
void AHbwSound::Walk(double Seconds)
{
	const FHbwVisit& Visit = Explorer->Visit;
	const double Metres = FVector2D::Distance(Visit.At, LastAt);
	LastAt = Visit.At;
	SinceStepS += Seconds;
	const bool bOnFoot = Visit.Mode == EHbwMode::Walk && Visit.Up < Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + EyesM + 0.5;
	if (!bOnFoot || Metres > JumpM)
	{
		SinceStepM = 0;
		return;
	}
	SinceStepM += Metres;
	if (SinceStepM < PaceM || SinceStepS < QuickestS)
	{
		return;
	}
	SinceStepM = SinceStepS = 0;
	Step(FVector(Visit.At, Visit.Up - EyesM), OwnStepLoud);
}

void AHbwSound::Step(const FVector& At, double Loud)
{
	const TArray<USoundBase*>& Steps = Explorer->InTemple() ? StoneSteps : EarthSteps;
	if (Loud * Master < Silent || Steps.IsEmpty())
	{
		return;
	}
	LastStep = Another(LastStep, Steps.Num());
	UGameplayStatics::PlaySoundAtLocation(this, Steps[LastStep], Placed(At), FRotator::ZeroRotator, float(Loud * Master * Whole * FMath::FRandRange(0.8, 1.1)), FMath::FRandRange(0.94f, 1.06f), 0, FromASpot);
}
