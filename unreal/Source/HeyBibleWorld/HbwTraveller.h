#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "HbwTraveller.generated.h"

class ADirectionalLight;
class APostProcessVolume;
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
	/** Near the temple it is morning, so that the sun stands before its golden front. */
	void TurnSun();
	/** In the realistic look, eyes get used to the shade of the covered walks. */
	void OpenEyes(double Seconds);
	void FitPicture();
	/** Forward and to the right, from the keys held down. */
	FVector2D Steps() const;
	bool Held(const FKey& Key) const;
	bool Pressed(const FKey& Key) const;

	UPROPERTY()
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY()
	TObjectPtr<UHbwExplorer> Explorer;

	/** The sun of this level and where the level put it, by day. */
	TWeakObjectPtr<ADirectionalLight> Sun;
	FRotator Afternoon = FRotator::ZeroRotator;
	double Morning = 0;
	/** The camera settings of this level, and how bright they were. */
	TWeakObjectPtr<APostProcessVolume> Settings;
	double Bright = 0;
	double Shade = 0;

	FVector2D Mouse = FVector2D::ZeroVector;
	bool bDragging = false;
	FIntPoint Picture = FIntPoint::ZeroValue;
};
