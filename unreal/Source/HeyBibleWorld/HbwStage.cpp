#include "HbwStage.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/LightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GeometryCacheComponent.h"
#include "HbwExplorer.h"
#include "HeyBibleWorld.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"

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
	UE_LOG(LogHbw, Display, TEXT("The stage has %d bodies, %d heads, %d lights and %d cards."), Bodies.Num(), Heads.Num(), Lights.Num(), Cards.Num());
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
	for (AActor* Card : Cards)
	{
		const FVector Way = Eye - Card->GetActorLocation();
		Card->SetActorRotation(FRotator(0, FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)) - 90, 0));
	}
}
