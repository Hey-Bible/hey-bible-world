#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HbwCrowd.generated.h"

class FJsonObject;
class UHbwExplorer;
class UInstancedStaticMeshComponent;

/**
 * The people in the courts of the temple: crowd.json from unreal/Models/crowd.py says who they are and where. Everybody who does
 * the same thing is a copy of one mesh, and its material moves arms, legs and clothes. Here they only get from place to place.
 */
UCLASS()
class AHbwCrowd : public AActor
{
	GENERATED_BODY()

public:
	AHbwCrowd();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;
	virtual void Tick(float Seconds) override;

private:
	/** A closed line that people walk along, with a point about every metre. Metres from the middle of the temple. */
	struct FRound
	{
		TArray<FVector2D> Points;
		double Long = 1;
		double Speed = 1;
		double Up = 0;
	};

	struct FWalker
	{
		int32 Round = 0;
		double Along = 0;
		double Aside = 0;
		double Size = 1;
	};

	/** All copies of one recording. The first ones walk, if it is a walk. */
	struct FTroop
	{
		TArray<FTransform> Places;
		TArray<FTransform> Before;
		TArray<float> Numbers;
		TArray<FWalker> Walkers;
	};

	bool Load(const FString& Path);
	void ReadPerson(const FJsonObject& Person, const FJsonObject& Root);
	FTransform PlaceOf(const FWalker& Walker, double Now) const;
	void Tell();

	UPROPERTY()
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Bodies;

	UPROPERTY()
	TObjectPtr<UHbwExplorer> Explorer;

	TMap<FString, FTroop> Troops;
	/** The troop of each of the Bodies. */
	TArray<FString> Names;
	TArray<FRound> Rounds;
	FVector Middle = FVector::ZeroVector;
	/** What CrowdSeconds was when this level opened. */
	double Began = 0;
};
