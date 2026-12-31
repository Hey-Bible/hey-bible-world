#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HbwCrowd.generated.h"

class FJsonObject;
class UHbwExplorer;
class UInstancedStaticMeshComponent;

/**
 * The people of one place, with their animals and what they stand around: crowd_<place>.json from unreal/Models/crowd.py or
 * villagers.py says who they are and where. Everybody who does the same thing is a copy of one mesh, and its material moves
 * arms, legs and clothes. Here they only get from place to place.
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

	/** Set this before the actor is finished. */
	FString Place;

private:
	/** A closed line that people walk along, with a point about every metre. Metres from the middle of the crowd. */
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
		/** Where in its loop the recording starts, and how many times a second it goes round. */
		double Phase = 0;
		double Rate = 1;
	};

	/** A number of one of them that goes softly to where it should be. */
	struct FEased
	{
		float Now = 0;
		float Pace = 0;
		bool bMoves = false;
	};

	/** What the head of one of them does. */
	struct FHead
	{
		/** Radians that the head is turned to the side, how friendly it looks from 0 to 1, and radians that the eyes are turned in the head. */
		FEased Look;
		FEased Warm;
		FEased Gaze;
		/** Seconds until they look at the visitor, or look away again. */
		float Wait = 0;
		bool bNear = false;
		bool bLooks = false;
	};

	/** Somebody in a scene who speaks to all who are near, for a part of its clock. */
	struct FCall
	{
		FVector2D At = FVector2D::ZeroVector;
		double From = 0;
		double To = 0;
		double Within = 0;
	};

	/** All copies of one recording. The first ones walk, if it is a walk. */
	struct FTroop
	{
		TArray<FTransform> Places;
		TArray<FTransform> Before;
		TArray<float> Numbers;
		TArray<FWalker> Walkers;
		/** How far around each of them nobody else can be. */
		double Wide = 0;
		/** One for each, or none if they do not look up from what they do. */
		TArray<FHead> Heads;
	};

	bool Load(const FString& Path);
	void ReadPerson(const FJsonObject& Person, const FJsonObject& Root);
	FVector OnGround(const FVector2D& Spot, double Up) const;
	FTransform PlaceOf(const FWalker& Walker, double Now) const;
	void Tell();
	/** Takes a number of one of them on towards what is wanted, and tells the material what it is and what it was. */
	static void Ease(UInstancedStaticMeshComponent& Body, int32 Who, int32 Number, FEased& Value, float Wanted, float Over, float Seconds);
	/** Turns the heads of those who notice something: the visitor beside them, or somebody who speaks. */
	void Notice(FTroop& Troop, UInstancedStaticMeshComponent& Body, float Seconds);
	/** How far somebody at this place would turn their head to look at a spot, in radians. False if that is more than `Widest`. */
	static bool Reaches(const FTransform& Stands, const FVector2D& Spot, float Widest, float& OutTurn);
	/** Whether the visitor holds the look of this one now. */
	bool Glances(FHead& Head, const FVector2D& At, double Up, float Seconds);
	const FCall* Heard(const FVector2D& At, int32 Who) const;
	/** Whether a foot came down since the last frame. */
	bool Steps(const FWalker& Walker, double Seconds) const;

	UPROPERTY()
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Bodies;

	UPROPERTY()
	TObjectPtr<UHbwExplorer> Explorer;

	TMap<FString, FTroop> Troops;
	/** The troop of each of the Bodies. */
	TArray<FString> Names;
	TArray<FRound> Rounds;
	TArray<FCall> Calls;
	FRandomStream Chance;
	FVector Middle = FVector::ZeroVector;
	/** They stand on the land itself, and not on a floor whose height the file gives. */
	bool bOnLand = false;
	/** What CrowdSeconds was when this level opened. */
	double Began = 0;
	/** Where in the loop of a walk a foot comes down. */
	TArray<double> Strikes;
};
