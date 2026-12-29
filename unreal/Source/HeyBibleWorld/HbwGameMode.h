#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "HbwGameMode.generated.h"

/** Walking over the land. Only the app uses it: films and speed tests open the levels without it. */
UCLASS()
class AHbwGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AHbwGameMode();
	virtual void StartPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;

private:
	TSharedPtr<class SHbwOverlay> Overlay;
};
