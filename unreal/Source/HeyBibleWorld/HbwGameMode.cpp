#include "HbwGameMode.h"

#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HbwExplorer.h"
#include "HbwOverlay.h"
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
	Player->SetShowMouseCursor(true);
	FInputModeGameAndUI Input;
	Input.SetHideCursorDuringCapture(false);
	Input.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	Player->SetInputMode(Input);
	GetWorld()->GetGameViewport()->AddViewportWidgetContent(SNew(SHbwOverlay).Explorer(Explorer).Player(Player));
}
