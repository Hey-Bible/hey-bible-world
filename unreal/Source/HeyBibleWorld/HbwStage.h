#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HbwStage.generated.h"

class UGeometryCacheComponent;
class ULightComponent;
class UMaterialParameterCollection;
class USkeletalMeshComponent;
struct FHbwMoment;

/**
 * Plays a scene around the visitor. The level says what moves, by the actor tags that unreal/Scripts/render.py also reads:
 * `clock` for the people and animals and for the heads of the people, `cue:<name>` for a light that follows a cue, and
 * `faces-camera` for a flat card of light.
 */
UCLASS()
class AHbwStage : public AActor
{
	GENERATED_BODY()

public:
	AHbwStage();
	virtual void BeginPlay() override;
	virtual void Tick(float Seconds) override;

private:
	struct FCueLight
	{
		TWeakObjectPtr<ULightComponent> Light;
		FName Cue;
		float Full = 0;
	};

	void Show(const FHbwMoment& Moment, double Clock);

	UPROPERTY()
	TArray<TObjectPtr<UGeometryCacheComponent>> Bodies;

	UPROPERTY()
	TArray<TObjectPtr<USkeletalMeshComponent>> Heads;

	UPROPERTY()
	TArray<TObjectPtr<AActor>> Cards;

	/** The numbers that the sky and the light read. */
	UPROPERTY()
	TObjectPtr<UMaterialParameterCollection> Numbers;

	TArray<FCueLight> Lights;
};
