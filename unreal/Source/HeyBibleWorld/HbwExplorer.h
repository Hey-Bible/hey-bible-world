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

/** Something the plan of a scene adds to what the Bible tells, and why. */
struct FHbwChoice
{
	FString Choice;
	FString Reason;
};

/** A scene that plays around the visitor, in a level of its own. Its page is like that of a place. */
struct FHbwMoment : FHbwPlace
{
	/** The place whose page offers it. */
	FString AtPlace;
	TArray<FHbwChoice> MadeUp;
	/** The folder of its two levels, and the file with the floor. */
	FString Level;
	FString Floor;
	/** The people around it: see AHbwCrowd::Place. Empty where there are none. */
	FString Crowd;
	/** Whether it plays inside the temple building. */
	bool bIndoors = false;
	/** The viewpoint in metres east, north and up, and the compass direction it looks in. */
	FVector Stage = FVector::ZeroVector;
	double Heading = 0;
	/** Where the visitor looks at the start. */
	double FaceDeg = 0;
	double TiltDeg = 0;
	double Fps = 30;
	int32 Frames = 0;
	/** The strength of each light, frame by frame. */
	TMap<FName, TArray<float>> Cues;

	/** The last frame shows the first pose again, so the scene stops before it. */
	double LongS() const { return (Frames - 2) / Fps; }
	float CueAt(const FName& Name, double Clock) const;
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
	/** Index of the page that is open, or none: first come the places, then the moments. */
	int32 Reading = INDEX_NONE;
	/** Seconds for which a sheet of paper still hides the land, while the land around a new spot is read from the disk. */
	double Veil = 0;
	/** Index of the scene that the visitor stands in, or none, and how far it has played. */
	int32 Moment = INDEX_NONE;
	double Clock = 0;
	bool bPlaying = false;
	/** A demo script holds the eyes where they are, as a camera on a stand: nearer to somebody than a visitor comes. */
	bool bHeld = false;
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
	/** Whether the visitor is on the platform of the temple, or above it. */
	bool InTemple() const;
	/** Whether the visitor stands under the roof of one of its covered walks. */
	bool InPortico() const;

	/** Opens the level of a scene, with the visitor at its edge, and starts it. */
	void EnterMoment(int32 Moment);
	/** Back to the land by day, at the place where the scene was. */
	void LeaveMoment();
	/** Stops the scene, or lets it go on. At its end it starts again. */
	void TogglePlay();
	void PlayAgain();
	/** The scene that the visitor stands in, or null. */
	const FHbwMoment* Playing() const;
	const FHbwPlace& PageAt(int32 Index) const;

	/** The nearest place, and how far it is in metres. */
	int32 Nearest(double& OutMetres) const;

	FHbwGround Ground;
	/** The middle of the platform of the temple, and half its size. Metres east and north. */
	FVector2D TempleAt = FVector2D::ZeroVector;
	FVector2D TempleHalf = FVector2D::ZeroVector;
	int32 TemplePlace = INDEX_NONE;
	/** How deep its covered walks are: on three sides, and in the south. */
	FVector2D TemplePorticoes = FVector2D::ZeroVector;
	TArray<FHbwPlace> Places;
	TArray<FHbwMoment> Moments;
	TArray<FHbwRoad> Roads;
	FHbwVisit Visit;
	/** How long the crowd has walked, in seconds. A level's own clock starts again when the look changes. */
	double CrowdSeconds = 0;
	/** From further away nobody hears a step. */
	static constexpr double HearStepsM = 14;
	/** Where somebody of the crowd put down a foot in this frame, near the visitor. Metres east, north and up. */
	TArray<FVector> Footfalls;
	/** The visitor turned the sound off. */
	bool bQuiet = false;
	bool bLoaded = false;

private:
	bool LoadPlaces(const FString& Folder);
	bool LoadTemple(const FString& Folder);
	bool LoadMoments(const FString& Folder);
	/** Opens the level that belongs to where the visitor is. */
	void OpenLevel(bool bStorybook);
	/** Out of a scene, if the visitor is in one: then the land by day must be opened. */
	bool EndMoment();
};
