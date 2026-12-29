#include "HbwStage.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GeometryCacheComponent.h"
#include "HAL/IConsoleManager.h"
#include "HbwExplorer.h"
#include "HeyBibleWorld.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
	// The lamps of the village are large sparks, made to be seen from afar. They shrink to nothing on the way there.
	constexpr double SparkGoneCm = 6000;
	constexpr double SparkFullCm = 25000;

	constexpr int32 ShadowLamps = 2;  // every lamp with shadows draws the whole stage again from six sides

	/** What a scene draws more coarsely than the land by day, to run smoothly with people in it. */
	const TPair<const TCHAR*, float> Lighter[] = {
		{TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"), 1.5f},
		{TEXT("r.Shadow.Virtual.ResolutionLodBiasLocal"), 1.0f},
		{TEXT("r.VolumetricFog"), 0.0f},
	};
}

AHbwStage::AHbwStage()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
}

void AHbwStage::BeginPlay()
{
	Super::BeginPlay();
	Numbers = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Shepherds/Materials/Cues.Cues"));
	if (!Numbers)
	{
		UE_LOG(LogHbw, Error, TEXT("The numbers of the night sky are missing. Run unreal/Scripts/shepherds.py."));
	}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* Actor = *It;
		if (Actor->ActorHasTag(TEXT("faces-camera")))
		{
			Actor->GetRootComponent()->SetMobility(EComponentMobility::Movable);
			Cards.Add(Actor);
		}
		UInstancedStaticMeshComponent* Crowd = Actor->FindComponentByClass<UInstancedStaticMeshComponent>();
		if (Crowd && Crowd->GetStaticMesh() && Crowd->GetStaticMesh()->GetName().Equals(TEXT("lamp"), ESearchCase::IgnoreCase))
		{
			KeepSparks(*Crowd);
		}
		if (Actor->ActorHasTag(TEXT("clock")))
		{
			if (UGeometryCacheComponent* Body = Actor->FindComponentByClass<UGeometryCacheComponent>())
			{
				Body->SetManualTick(true);
				Bodies.Add(Body);
			}
			if (USkeletalMeshComponent* Head = Actor->FindComponentByClass<USkeletalMeshComponent>())
			{
				Head->Stop();  // the clock of the scene moves it
				Head->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
				Head->AddTickPrerequisiteActor(this);  // or the head would be a frame behind the body
				Heads.Add(Head);
			}
		}
		for (const FName& Tag : Actor->Tags)
		{
			FString Cue = Tag.ToString();
			ULightComponent* Light = Cue.RemoveFromStart(TEXT("cue:")) ? Actor->FindComponentByClass<ULightComponent>() : nullptr;
			if (Light)
			{
				Lights.Add({Light, FName(Cue), Light->Intensity});
			}
		}
	}
	KeepStrongShadows();
	for (const TPair<const TCHAR*, float>& Setting : Lighter)
	{
		IConsoleVariable* Variable = IConsoleManager::Get().FindConsoleVariable(Setting.Key);
		Before.Add(Variable->GetFloat());
		Variable->SetWithCurrentPriority(Setting.Value);
	}
	UE_LOG(LogHbw, Display, TEXT("The stage has %d bodies, %d heads, %d lights, %d cards and %d far lamps."), Bodies.Num(), Heads.Num(), Lights.Num(), Cards.Num(), Sparks.Num());
}

void AHbwStage::EndPlay(const EEndPlayReason::Type Why)
{
	for (int32 K = 0; K < Before.Num(); ++K)
	{
		IConsoleManager::Get().FindConsoleVariable(Lighter[K].Key)->SetWithCurrentPriority(Before[K]);
	}
	Before.Reset();
	Super::EndPlay(Why);
}

void AHbwStage::KeepSparks(UInstancedStaticMeshComponent& Crowd)
{
	for (int32 K = 0; K < Crowd.GetInstanceCount(); ++K)
	{
		FSpark& Spark = Sparks.AddDefaulted_GetRef();
		Spark.Crowd = &Crowd;
		Spark.Index = K;
		Crowd.GetInstanceTransform(K, Spark.Full, true);
	}
}

void AHbwStage::DimSparks(const FVector& Eye)
{
	for (FSpark& Spark : Sparks)
	{
		const double Far = FVector::Dist(Eye, Spark.Full.GetLocation());
		const double Share = FMath::Clamp((Far - SparkGoneCm) / (SparkFullCm - SparkGoneCm), 0.001, 1.0);
		if (!Spark.Crowd.IsValid() || FMath::Abs(Share - Spark.Share) < 0.01)
		{
			continue;
		}
		Spark.Share = Share;
		FTransform Now = Spark.Full;
		Now.SetScale3D(Spark.Full.GetScale3D() * Share);
		Spark.Crowd->UpdateInstanceTransform(Spark.Index, Now, true, true, true);
	}
}

/** Only the strongest lamps throw shadows. In the films all do, but a film may take its time. */
void AHbwStage::KeepStrongShadows()
{
	TArray<UPointLightComponent*> Lamps;
	for (const FCueLight& Cue : Lights)
	{
		UPointLightComponent* Lamp = Cast<UPointLightComponent>(Cue.Light.Get());
		if (Lamp && Lamp->CastShadows)
		{
			Lamps.Add(Lamp);
		}
	}
	Lamps.Sort([](const UPointLightComponent& A, const UPointLightComponent& B) { return A.Intensity * A.AttenuationRadius > B.Intensity * B.AttenuationRadius; });
	for (int32 K = ShadowLamps; K < Lamps.Num(); ++K)
	{
		Lamps[K]->SetCastShadows(false);
	}
}

void AHbwStage::Tick(float Delta)
{
	Super::Tick(Delta);
	UHbwExplorer* Explorer = GetGameInstance()->GetSubsystem<UHbwExplorer>();
	const FHbwMoment* Moment = Explorer->Playing();
	if (!Moment)
	{
		return;
	}
	FHbwVisit& Visit = Explorer->Visit;
	// The scene waits behind the paper until the land is drawn.
	if (Visit.bPlaying && Visit.Veil <= 0)
	{
		Visit.Clock = FMath::Min(Visit.Clock + FMath::Min(Delta, 0.1f), Moment->LongS());
		Visit.bPlaying = Visit.Clock < Moment->LongS();
	}
	Show(*Moment, Visit.Clock);
}

void AHbwStage::Show(const FHbwMoment& Moment, double Clock)
{
	for (UGeometryCacheComponent* Body : Bodies)
	{
		Body->TickAtThisTime(Clock, true, false, false);
	}
	for (USkeletalMeshComponent* Head : Heads)
	{
		Head->SetPosition(Clock, false);
	}
	for (const FCueLight& Cue : Lights)
	{
		if (Cue.Light.IsValid())
		{
			Cue.Light->SetIntensity(Cue.Full * Moment.CueAt(Cue.Cue, Clock));
		}
	}
	if (Numbers)
	{
		for (const TPair<FName, TArray<float>>& Line : Moment.Cues)
		{
			UKismetMaterialLibrary::SetScalarParameterValue(this, Numbers, Line.Key, Moment.CueAt(Line.Key, Clock));
		}
		// Flames and stars go on when the people stand still at the end.
		UKismetMaterialLibrary::SetScalarParameterValue(this, Numbers, TEXT("Clock"), GetWorld()->GetTimeSeconds());
	}
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager)
	{
		return;
	}
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	DimSparks(Eye);
	for (AActor* Card : Cards)
	{
		const FVector Way = Eye - Card->GetActorLocation();
		Card->SetActorRotation(FRotator(0, FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)) - 90, 0));
	}
}
