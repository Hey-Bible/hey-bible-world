#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "HbwTraveller.generated.h"

class UCameraComponent;
class UHbwExplorer;
struct FKey;

/** The visitor: eyes that walk on the ground, fly over it, or follow a road. */
UCLASS()
class AHbwTraveller : public APawn
{
	GENERATED_BODY()

public:
	AHbwTraveller();
	virtual void BeginPlay() override;
	virtual void Tick(float Seconds) override;

private:
	void Look(double Seconds);
	void PressKeys();
	void Walk(double Seconds);
	void Fly(double Seconds);
	void FollowRoad(double Seconds);
	void StayNear();
	void Place();
	void FitPicture();
	/** Forward and to the right, from the keys held down. */
	FVector2D Steps() const;
	bool Held(const FKey& Key) const;
	bool Pressed(const FKey& Key) const;

	UPROPERTY()
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY()
	TObjectPtr<UHbwExplorer> Explorer;

	FVector2D Mouse = FVector2D::ZeroVector;
	bool bDragging = false;
	FIntPoint Picture = FIntPoint::ZeroValue;
};
