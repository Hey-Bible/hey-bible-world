#pragma once

#include "CoreMinimal.h"

/** The ground to walk on, what is in the way, and the roads: ground.bin from unreal/Models/explore.py. Metres east and north, up from the sea. */
class FHbwGround
{
public:
	bool Load(const FString& Path);

	/** Height of the ground, or of the temple platform on it. Past the edge of the land it is the height at the edge. */
	double HeightAt(double X, double Y) const;

	/** Whether the land leaves a straight line between two points free. */
	bool IsClear(const FVector& From, const FVector& To) const;

	/** Moves a point out of the houses, walls and temple buildings it stands in. */
	FVector2D PushOut(FVector2D At, double Radius) const;

	/** Keeps a point on the measured land. */
	FVector2D KeepInside(FVector2D At) const;

	/** One point every 20 m along each road, from Nazareth to Bethlehem. */
	TArray<TArray<FVector2D>> Roads;

private:
	struct FPatch
	{
		double X0 = 0, Y0 = 0, Half = 0;
		TArray<float> Axis;
		TArray<float> Heights;
	};

	struct FPlatform
	{
		FBox2D Area;
		double Top = 0;
	};

	double PatchHeight(const FPatch& Patch, double X, double Y) const;
	double LandHeight(double X, double Y) const;
	static FIntPoint Bucket(const FVector2D& At);

	int32 Cols = 0, Rows = 0;
	double Step = 1, West = 0, North = 0;
	TArray<float> Land;
	TArray<FPatch> Patches;
	TMultiMap<FIntPoint, FVector> Blocks;
	TArray<FPlatform> Platforms;
	TArray<FBox2D> Buildings;
};
