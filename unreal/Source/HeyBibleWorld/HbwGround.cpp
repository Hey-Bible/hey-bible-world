#include "HbwGround.h"

#include "Algo/BinarySearch.h"
#include "HeyBibleWorld.h"
#include "Misc/FileHelper.h"
#include "Serialization/LargeMemoryReader.h"

namespace
{
	const ANSICHAR Magic[] = "HBWG0002";
	const ANSICHAR FloorMagic[] = "HBWF0001";
	constexpr double SceneM = 17.0;  // the scenes take away the houses of the village that are nearer than this
	constexpr double BucketM = 16.0;  // wider than the widest house and a person together

	template <typename T>
	void ReadMany(FArchive& From, TArray<T>& Into, int64 Count)
	{
		Into.SetNumUninitialized(Count);
		From.Serialize(Into.GetData(), Count * sizeof(T));
	}
}

bool FHbwGround::Load(const FString& Path)
{
	TArray64<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *Path))
	{
		UE_LOG(LogHbw, Error, TEXT("There is no %s. Run unreal/Models/explore.py."), *Path);
		return false;
	}
	FLargeMemoryReader From(Bytes.GetData(), Bytes.Num());
	ANSICHAR Found[8];
	From.Serialize(Found, 8);
	if (FMemory::Memcmp(Found, Magic, 8) != 0)
	{
		UE_LOG(LogHbw, Error, TEXT("%s has another format. Run unreal/Models/explore.py again."), *Path);
		return false;
	}
	From << Cols << Rows << Step << West << North;
	ReadMany(From, Land, int64(Cols) * Rows);

	int32 Count = 0;
	From << Count;
	Patches.SetNum(Count);
	for (FPatch& Patch : Patches)
	{
		int32 Size = 0;
		From << Size << Patch.X0 << Patch.Y0 << Patch.Half;
		ReadMany(From, Patch.Axis, Size);
		ReadMany(From, Patch.Heights, int64(Size) * Size);
	}

	From << Count;
	TArray<double> Numbers;
	ReadMany(From, Numbers, int64(Count) * 3);
	for (int32 K = 0; K < Count; ++K)
	{
		const FVector Circle(Numbers[K * 3], Numbers[K * 3 + 1], Numbers[K * 3 + 2]);
		Blocks.Add(Bucket(FVector2D(Circle)), Circle);
	}

	From << Count;
	ReadMany(From, Numbers, int64(Count) * 5);
	for (int32 K = 0; K < Count; ++K)
	{
		const double* Row = &Numbers[K * 5];
		Platforms.Add({FBox2D(FVector2D(Row[0], Row[1]), FVector2D(Row[2], Row[3])), Row[4]});
	}

	From << Count;
	ReadMany(From, Numbers, int64(Count) * 4);
	for (int32 K = 0; K < Count; ++K)
	{
		const double* Row = &Numbers[K * 4];
		Buildings.Add(FBox2D(FVector2D(Row[0], Row[1]), FVector2D(Row[2], Row[3])));
	}

	From << Count;
	Roads.SetNum(Count);
	for (TArray<FVector2D>& Road : Roads)
	{
		int32 Size = 0;
		From << Size;
		ReadMany(From, Road, Size);
	}
	if (From.IsError())
	{
		UE_LOG(LogHbw, Error, TEXT("%s is cut short. Run unreal/Models/explore.py again."), *Path);
		return false;
	}
	return true;
}

FIntPoint FHbwGround::Bucket(const FVector2D& At)
{
	return FIntPoint(FMath::FloorToInt32(At.X / BucketM), FMath::FloorToInt32(At.Y / BucketM));
}

FVector2D FHbwGround::KeepInside(FVector2D At) const
{
	const double Edge = 500;
	return FVector2D(FMath::Clamp(At.X, West + Edge, West + (Cols - 1) * Step - Edge), FMath::Clamp(At.Y, North - (Rows - 1) * Step + Edge, North - Edge));
}

/** On the triangles of the land itself: its cells are cut from north-west to south-east, as in country.py. */
double FHbwGround::LandHeight(double X, double Y) const
{
	if (Land.IsEmpty())
	{
		return 0;
	}
	const double C = FMath::Clamp((X - West) / Step, 0.0, Cols - 1.0001), R = FMath::Clamp((North - Y) / Step, 0.0, Rows - 1.0001);
	const int64 J = int64(C), I = int64(R);
	const double Fc = C - J, Fr = R - I;
	const float* At = &Land[I * Cols + J];
	const double A = At[0], B = At[1], Below = At[Cols], D = At[Cols + 1];
	return Fr >= Fc ? A + Fr * (Below - A) + Fc * (D - Below) : A + Fc * (B - A) + Fr * (D - B);
}

double FHbwGround::PatchHeight(const FPatch& Patch, double X, double Y) const
{
	const int32 Size = Patch.Axis.Num();
	const auto Cell = [&Patch, Size](double Value, int32& Index, double& Part)
	{
		Index = FMath::Clamp(Algo::UpperBound(Patch.Axis, float(Value)) - 1, 0, Size - 2);
		Part = FMath::Clamp((Value - Patch.Axis[Index]) / (Patch.Axis[Index + 1] - Patch.Axis[Index]), 0.0, 1.0);
	};
	int32 J = 0, I = 0;
	double Fc = 0, Fr = 0;
	Cell(X - Patch.X0, J, Fc);
	Cell(Patch.Y0 - Y, I, Fr);  // rows run from the north, and the axis is the same both ways
	const float* At = &Patch.Heights[I * Size + J];
	return FMath::Lerp(FMath::Lerp(double(At[0]), double(At[1]), Fc), FMath::Lerp(double(At[Size]), double(At[Size + 1]), Fc), Fr);
}

bool FHbwGround::LoadFloor(const FString& Path, const FVector& Stage, double Heading)
{
	TArray64<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *Path) || Bytes.Num() < 32 || FMemory::Memcmp(Bytes.GetData(), FloorMagic, 8) != 0)
	{
		UE_LOG(LogHbw, Error, TEXT("%s is missing or has another format. Run unreal/Models/moments.py."), *Path);
		return false;
	}
	FLargeMemoryReader From(Bytes.GetData(), Bytes.Num());
	From.Seek(8);
	From << Floor.HeightCount << Floor.HeightGap << Floor.RoomCount << Floor.RoomGap;
	ReadMany(From, Floor.Heights, int64(Floor.HeightCount) * Floor.HeightCount);
	ReadMany(From, Floor.Room, int64(Floor.RoomCount) * Floor.RoomCount);
	const double Angle = FMath::DegreesToRadians(Heading);
	Floor.Ahead = FVector2D(FMath::Sin(Angle), FMath::Cos(Angle));
	Floor.Right = FVector2D(Floor.Ahead.Y, -Floor.Ahead.X);
	Floor.Stage = Stage;
	Floor.Half = Floor.HeightGap * (Floor.HeightCount - 1) / 2;
	Floor.bThere = !From.IsError();
	return Floor.bThere;
}

void FHbwGround::ClearFloor()
{
	Floor = FFloor();
}

FVector2D FHbwGround::FFloor::OnStage(const FVector2D& At) const
{
	const FVector2D Away = At - FVector2D(Stage);
	return FVector2D(Away | Right, Away | Ahead);
}

bool FHbwGround::FFloor::Holds(const FVector2D& Spot) const
{
	return bThere && FMath::Max(FMath::Abs(Spot.X), FMath::Abs(Spot.Y)) < Half;
}

double FHbwGround::FFloor::Read(const TArray<float>& Grid, int32 Count, double Gap, double Half, const FVector2D& Spot)
{
	const double C = FMath::Clamp((Spot.X + Half) / Gap, 0.0, Count - 1.001), R = FMath::Clamp((Spot.Y + Half) / Gap, 0.0, Count - 1.001);
	const int32 I = int32(R), J = int32(C), K = I * Count + J;
	return FMath::BiLerp(double(Grid[K]), double(Grid[K + 1]), double(Grid[K + Count]), double(Grid[K + Count + 1]), C - J, R - I);
}

/** Away from the nearest thing, along the slope of the map of free room. */
FVector2D FHbwGround::PushOutOfScene(FVector2D At, double Radius) const
{
	FVector2D Spot = Floor.OnStage(At);
	const auto Room = [this](const FVector2D& Here) { return FFloor::Read(Floor.Room, Floor.RoomCount, Floor.RoomGap, Floor.Half, Here); };
	for (int32 Pass = 0; Pass < 4 && Floor.Holds(Spot); ++Pass)
	{
		const double Short = Radius - Room(Spot), D = Floor.RoomGap;
		if (Short <= 0)
		{
			break;
		}
		const FVector2D Slope(Room(Spot + FVector2D(D, 0)) - Room(Spot - FVector2D(D, 0)), Room(Spot + FVector2D(0, D)) - Room(Spot - FVector2D(0, D)));
		Spot += Slope.GetSafeNormal() * Short;
	}
	return FVector2D(Floor.Stage) + Floor.Right * Spot.X + Floor.Ahead * Spot.Y;
}

double FHbwGround::HeightAt(double X, double Y) const
{
	const FVector2D Spot = Floor.bThere ? Floor.OnStage(FVector2D(X, Y)) : FVector2D::ZeroVector;
	if (Floor.Holds(Spot))
	{
		return Floor.Stage.Z + FFloor::Read(Floor.Heights, Floor.HeightCount, Floor.HeightGap, Floor.Half, Spot);
	}
	for (const FPlatform& Platform : Platforms)
	{
		if (Platform.Area.IsInside(FVector2D(X, Y)))
		{
			return Platform.Top;
		}
	}
	for (const FPatch& Patch : Patches)
	{
		if (FMath::Max(FMath::Abs(X - Patch.X0), FMath::Abs(Y - Patch.Y0)) < Patch.Half)
		{
			return PatchHeight(Patch, X, Y);
		}
	}
	return LandHeight(X, Y);
}

bool FHbwGround::IsClear(const FVector& From, const FVector& To) const
{
	constexpr int32 Parts = 80;
	for (int32 K = 1; K < Parts; ++K)
	{
		const FVector Point = FMath::Lerp(From, To, double(K) / Parts);
		if (HeightAt(Point.X, Point.Y) > Point.Z)
		{
			return false;
		}
	}
	return true;
}

FVector2D FHbwGround::PushOut(FVector2D At, double Radius) const
{
	TArray<FVector, TInlineAllocator<16>> Near;
	for (int32 I = -1; I <= 1; ++I)
	{
		for (int32 J = -1; J <= 1; ++J)
		{
			Blocks.MultiFind(Bucket(At) + FIntPoint(I, J), Near);
		}
	}
	if (Floor.bThere)
	{
		At = PushOutOfScene(At, Radius);
		Near.RemoveAll([this](const FVector& Circle) { return FVector2D::Distance(FVector2D(Circle), FVector2D(Floor.Stage)) < SceneM; });
	}
	for (int32 Pass = 0; Pass < 3; ++Pass)  // between two houses, one push can lead into the other
	{
		for (const FVector& Circle : Near)
		{
			const FVector2D Away = At - FVector2D(Circle);
			const double Wanted = Circle.Z + Radius, Gap = Away.Size();
			if (Gap < Wanted)
			{
				At = FVector2D(Circle) + (Gap > 0.01 ? Away / Gap : FVector2D(0, -1)) * Wanted;
			}
		}
		for (const FBox2D& Building : Buildings)  // out through the nearest side
		{
			const double ToWest = At.X - (Building.Min.X - Radius), ToEast = Building.Max.X + Radius - At.X;
			const double ToSouth = At.Y - (Building.Min.Y - Radius), ToNorth = Building.Max.Y + Radius - At.Y;
			const double Least = FMath::Min(FMath::Min(ToWest, ToEast), FMath::Min(ToSouth, ToNorth));
			if (Least <= 0)
			{
				continue;
			}
			if (Least == ToWest || Least == ToEast)
			{
				At.X += Least == ToWest ? -ToWest : ToEast;
			}
			else
			{
				At.Y += Least == ToSouth ? -ToSouth : ToNorth;
			}
		}
	}
	return At;
}
