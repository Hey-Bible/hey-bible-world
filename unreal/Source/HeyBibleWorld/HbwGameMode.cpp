#include "HbwGameMode.h"

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HbwCrowd.h"
#include "HbwExplorer.h"
#include "HbwOverlay.h"
#include "HbwSound.h"
#include "HbwStage.h"
#include "HbwTraveller.h"

AHbwGameMode::AHbwGameMode()
{
	DefaultPawnClass = AHbwTraveller::StaticClass();
}

void AHbwGameMode::StartPlay()
{
	Super::StartPlay();
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	UHbwExplorer* Explorer = GetGameInstance()->GetSubsystem<UHbwExplorer>();
	if (!Player || !GetWorld()->GetGameViewport())
	{
		return;
	}
	TArray<FString> Crowds = {TEXT("temple"), TEXT("bethlehem")};
	if (const FHbwMoment* Moment = Explorer->Playing())
	{
		GetWorld()->SpawnActor<AHbwStage>();
		Crowds = {Moment->Crowd};
	}
	for (const FString& Place : Crowds)
	{
		if (Place.IsEmpty())
		{
			continue;
		}
		AHbwCrowd* Crowd = GetWorld()->SpawnActorDeferred<AHbwCrowd>(AHbwCrowd::StaticClass(), FTransform::Identity);
		Crowd->Place = Place;
		Crowd->FinishSpawning(FTransform::Identity);
	}
	GetWorld()->SpawnActor<AHbwSound>();
	GAreScreenMessagesEnabled = false;  // the engine writes its notes for developers across the picture; the log has them too
	Player->SetShowMouseCursor(true);
	FInputModeGameAndUI Input;
	Input.SetHideCursorDuringCapture(false);
	Input.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	Player->SetInputMode(Input);
	GetWorld()->GetGameViewport()->AddViewportWidgetContent(SAssignNew(Overlay, SHbwOverlay).Explorer(Explorer).Player(Player));
}

/** The viewport outlives the level, so it would keep the old overlay under the next one. */
void AHbwGameMode::EndPlay(const EEndPlayReason::Type Why)
{
	if (Overlay && GetWorld()->GetGameViewport())
	{
		GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Overlay.ToSharedRef());
	}
	Overlay.Reset();
	Super::EndPlay(Why);
}
