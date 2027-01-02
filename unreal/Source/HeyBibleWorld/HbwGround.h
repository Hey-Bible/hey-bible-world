#pragma once

#include "CoreMinimal.h"

/** The ground to walk on, what is in the way, and the roads: ground.bin from unreal/Models/explore.py. Metres east and north, up from the sea. */
class FHbwGround
{
public:
	bool Load(const FString& Path);

	/** The floor of a scene, and what blocks the way there. It lies over the land until ClearFloor. A scene `bIndoors` plays inside the temple building, which is solid otherwise. */
	bool LoadFloor(const FString& Path, const FVector& Stage, double Heading, bool bIndoors);

	/** The courts and steps of the temple. They are always there. */
	bool LoadTemple(const FString& Path, const FVector& Middle);
	void ClearFloor();

	/** Height of the ground, or of the temple courts on it. Past the edge of the land it is the height at the edge. */
	double HeightAt(double X, double Y) const;

	/** Whether the land leaves a straight line between two points free. */
	bool IsClear(const FVector& From, const FVector& To) const;

	/** Moves the end of a step out of the houses, walls and temple buildings it is in, and off people. A walker who is already nearer than that only comes no nearer. */
	FVector2D PushOut(const FVector2D& From, FVector2D At, double Radius) const;

	/** Keeps a point on the measured land. */
	FVector2D KeepInside(FVector2D At) const;

	/** People, animals and things that are not part of a scene: x, y and how far around it nobody else can be. */
	struct FCrowd
	{
		TArray<FVector> Standing;
		/** The visitor walks around these too, but they do not push one who stands still. */
		TArray<FVector> Walking;
	};
	TMap<FString, FCrowd> Crowds;

	/** One point every 20 m along each road, from Nazareth to Bethlehem. */
	TArray<TArray<FVector2D>> Roads;

private:
	struct FPatch
	{
		double X0 = 0, Y0 = 0, Half = 0;
		TArray<float> Axis;
		TArray<float> Heights;
	};

	/** Two grids over a scene or the temple, in metres right of and forward from its middle. Their rows run forward. */
	struct FFloor
	{
		bool bThere = false;
		FVector Stage = FVector::ZeroVector;
		FVector2D Right = FVector2D::ZeroVector;
		FVector2D Ahead = FVector2D::ZeroVector;
		double Half = 0;
		int32 HeightCount = 0;
		double HeightGap = 0;
		TArray<float> Heights;
		int32 RoomCount = 0;
		double RoomGap = 0;
		/** Metres to the nearest thing in the way. Below zero deep inside something that nobody can walk out of. */
		TArray<float> Room;

		bool Load(const FString& Path, const FVector& Middle, double Heading);
		FVector2D OnStage(const FVector2D& At) const;
		bool Holds(const FVector2D& Spot) const;
		double HeightAt(const FVector2D& Spot) const;
		FVector2D PushOut(const FVector2D& At, double Radius) const;
		static double Read(const TArray<float>& Grid, int32 Count, double Gap, double Half, const FVector2D& Spot);
	};

	double PatchHeight(const FPatch& Patch, double X, double Y) const;
	double LandHeight(double X, double Y) const;
	static FIntPoint Bucket(const FVector2D& At);

	int32 Cols = 0, Rows = 0;
	double Step = 1, West = 0, North = 0;
	TArray<float> Land;
	TArray<FPatch> Patches;
	TMultiMap<FIntPoint, FVector> Blocks;
	FFloor Floor;
	bool bInTemple = false;
	FFloor Temple;
};
