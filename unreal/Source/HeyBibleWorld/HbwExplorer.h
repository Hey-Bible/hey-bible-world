#pragma once

#include "CoreMinimal.h"
#include "HbwGround.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "HbwExplorer.generated.h"

/** One view on something, how sure it is, and where it comes from. */
struct FHbwPosition
{
	FString Claim;
	FString Confidence;
	TArray<FString> Sources;
};

struct FHbwClaim : FHbwPosition
{
	TArray<FHbwPosition> Others;
};

struct FHbwEvent
{
	FString Name;
	FString Passages;
};

struct FHbwPlace
{
	FString Id;
	FString Name;
	FString Original;
	FString Summary;
	TArray<FHbwClaim> Claims;
	TArray<FHbwEvent> Events;
	/** The cited point, and where a visitor arrives and what they then face. Metres east and north. */
	FVector2D At = FVector2D::ZeroVector;
	FVector2D Arrive = FVector2D::ZeroVector;
	FVector2D Face = FVector2D::ZeroVector;
};

struct FHbwRoad
{
	FString Name;
	double Km = 0;
};

enum class EHbwMode : uint8
{
	Walk,
	Fly,
	Road,
};

/** Where the visitor is. It outlives a level, so the look can change under their feet. */
struct FHbwVisit
{
	bool bStarted = false;
	EHbwMode Mode = EHbwMode::Walk;
	FVector2D At = FVector2D::ZeroVector;
	/** Of the eyes, in metres above the sea. */
	double Up = 0;
	/** Degrees from north, clockwise, and up from level. */
	double Heading = 0;
	double Tilt = 0;
	int32 Road = 0;
	double AlongRoadM = 0;
	/** What the visitor picked with the mouse wheel: 1 is the usual speed. */
	double Haste = 1;
	/** Index of the place whose page is open, or none. */
	int32 Reading = INDEX_NONE;
	/** Seconds for which a sheet of paper still hides the land, while the land around a new spot is read from the disk. */
	double Veil = 0;
};

/** What the app knows (the places and the ground) and where the visitor is. */
UCLASS()
class UHbwExplorer : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** A jump further than this shows land that must first be read from the disk. */
	static constexpr double FarM = 3000;

	void GoTo(int32 Place);
	void SetMode(EHbwMode Mode);
	void FollowRoad(int32 Road);
	void SwitchLook();
	/** Opens the page about the nearest place, or closes the page that is open. */
	void ToggleReading();
	bool IsStorybook() const;

	/** The nearest place, and how far it is in metres. */
	int32 Nearest(double& OutMetres) const;

	FHbwGround Ground;
	TArray<FHbwPlace> Places;
	TArray<FHbwRoad> Roads;
	FHbwVisit Visit;
	bool bLoaded = false;

private:
	bool LoadPlaces(const FString& Folder);
};
