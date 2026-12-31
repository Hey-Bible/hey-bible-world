#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HbwSound.generated.h"

class FJsonObject;
class UAudioComponent;
class UHbwExplorer;
class USoundAttenuation;
class USoundBase;

/**
 * What the visitor hears: sounds that are all around, sounds that come from one spot, and steps. unreal/Models/sounds.py says what
 * is where. How loud a sound is follows from how far away the visitor is, and is worked out here and not by the engine.
 */
UCLASS()
class AHbwSound : public AActor
{
	GENERATED_BODY()

public:
	AHbwSound();
	virtual void BeginPlay() override;
	virtual void Tick(float Seconds) override;

private:
	/** A sound that goes on, or comes back after a pause. */
	struct FSource
	{
		TArray<USoundBase*> Sounds;
		TObjectPtr<UAudioComponent> Voice;
		/** Metres east, north and up. A bed without a region is everywhere. */
		FVector At = FVector::ZeroVector;
		bool bEverywhere = false;
		/** Whether it comes from its spot, or from all sides. */
		bool bSpot = false;
		double Loud = 0, Full = 0, Gone = 0;
		/** Metres above the ground at which it is gone, or 0. */
		double High = 0;
		/** Seconds between two times, or 0 for a loop. */
		FVector2D Pause = FVector2D::ZeroVector;
		double Wait = 0;
		/** Which of its sounds it played last. */
		int32 Last = 0;
		double Volume = 0;
	};

	bool Load(const FString& Path);
	void ReadSource(const FJsonObject& From, bool bSpot);
	USoundBase* Find(const FString& Name);
	double LoudnessOf(const FSource& Source) const;
	void Play(FSource& Source, double Seconds);
	void Walk(double Seconds);
	void Step(const FVector& At, double Loud);
	FVector Ears() const;

	TArray<FSource> Sources;
	TArray<USoundBase*> EarthSteps, StoneSteps;

	/** Keeps the sounds and voices above in memory. */
	UPROPERTY()
	TArray<TObjectPtr<UObject>> Kept;

	UPROPERTY()
	TObjectPtr<USoundAttenuation> FromASpot;

	UPROPERTY()
	TObjectPtr<UHbwExplorer> Explorer;

	/** 0 to 1: it comes up softly when a level opens, and goes when the visitor turns the sound off. */
	double Master = 0;
	FVector2D LastAt = FVector2D::ZeroVector;
	double SinceStepM = 0;
	double SinceStepS = 0;
	int32 LastStep = 0;
};
