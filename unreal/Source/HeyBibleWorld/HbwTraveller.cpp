#include "HbwTraveller.h"

#include "Camera/CameraComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HbwExplorer.h"
#include "InputCoreTypes.h"

namespace
{
	constexpr double EyesM = 1.65;
	constexpr double BodyM = 0.45;
	constexpr double SlimM = 0.25;  // in a scene there are doors and people to pass
	constexpr double WalkMps = 3.0;  // a little faster than people walk, or nothing seems to happen
	constexpr double RunMps = 14.0;
	constexpr double SceneWalkMps = 1.6;  // the people of a scene walk too
	constexpr double SceneRunMps = 5.0;
	constexpr double SceneM = 1500.0;  // the land around a scene has houses and trees only near by
	constexpr double RoadMps = 120.0;
	constexpr double RoadUpM = 45.0;
	constexpr double DegreesPerPixel = 0.12;
	constexpr double TurnDps = 70.0;
	constexpr double MorningM = 900.0, AfternoonM = 3000.0;  // from the temple
	const FRotator MorningSun(-26, 106 + 90, 0);  // from the east, where the temple looks: about half past eight in spring
	constexpr double ShadeStops = 1.3;  // how much brighter the picture gets under a roof
	constexpr double NoonDeg = 18.0;  // how much higher the sun stands half way between

	double Ease(double Now, double Wanted, double Seconds, double Speed)
	{
		return FMath::Lerp(Now, Wanted, 1 - FMath::Exp(-Speed * Seconds));
	}

	double EaseAngle(double Now, double Wanted, double Seconds, double Speed)
	{
		return Now + FMath::FindDeltaAngleDegrees(Now, Wanted) * (1 - FMath::Exp(-Speed * Seconds));
	}

	FVector2D Ahead(double Heading)
	{
		const double Angle = FMath::DegreesToRadians(Heading);
		return FVector2D(FMath::Sin(Angle), FMath::Cos(Angle));
	}
}

AHbwTraveller::AHbwTraveller()
{
	PrimaryActorTick.bCanEverTick = true;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->FieldOfView = 70;
	RootComponent = Camera;
}

void AHbwTraveller::BeginPlay()
{
	Super::BeginPlay();
	Explorer = GetGameInstance()->GetSubsystem<UHbwExplorer>();
	if (Explorer->bLoaded)
	{
		Place();
	}
	if (Explorer->Playing())  // a scene has a light of its own
	{
		return;
	}
	TActorIterator<ADirectionalLight> Light(GetWorld());
	if (Light)
	{
		Sun = *Light;
		Afternoon = Sun->GetActorRotation();
	}
	TActorIterator<APostProcessVolume> Volume(GetWorld());
	if (Volume && !Explorer->IsStorybook())
	{
		Settings = *Volume;
		Bright = Settings->Settings.AutoExposureBias;
	}
}

void AHbwTraveller::Tick(float Delta)
{
	Super::Tick(Delta);
	if (!Explorer->bLoaded || !GetController<APlayerController>())
	{
		return;
	}
	const double Seconds = FMath::Min(Delta, 0.1f);  // after a hitch, do not jump
	FitPicture();
	PressKeys();
	Look(Seconds);
	switch (Explorer->Visit.Mode)
	{
	case EHbwMode::Walk:
		Walk(Seconds);
		break;
	case EHbwMode::Fly:
		Fly(Seconds);
		break;
	case EHbwMode::Road:
		FollowRoad(Seconds);
		break;
	}
	StayNear();
	Place();
	TurnSun();
	OpenEyes(Seconds);
}

bool AHbwTraveller::Held(const FKey& Key) const
{
	return GetController<APlayerController>()->IsInputKeyDown(Key);
}

bool AHbwTraveller::Pressed(const FKey& Key) const
{
	return GetController<APlayerController>()->WasInputKeyJustPressed(Key);
}

void AHbwTraveller::PressKeys()
{
	FHbwVisit& Visit = Explorer->Visit;
	if (Pressed(EKeys::F))
	{
		Explorer->SetMode(Visit.Mode == EHbwMode::Walk ? EHbwMode::Fly : EHbwMode::Walk);
	}
	if (Pressed(EKeys::L))
	{
		Explorer->SwitchLook();
	}
	if (Pressed(EKeys::I))
	{
		Explorer->ToggleReading();
	}
	if (Pressed(EKeys::M))
	{
		Explorer->bQuiet = !Explorer->bQuiet;
	}
	if (Pressed(EKeys::Escape))
	{
		Visit.Reading = INDEX_NONE;
	}
	if (Pressed(EKeys::P))
	{
		Explorer->TogglePlay();
	}
	if (Pressed(EKeys::R) && Explorer->Playing())
	{
		Explorer->PlayAgain();
	}
	if (Pressed(EKeys::MouseScrollUp))
	{
		Visit.Haste = FMath::Min(Visit.Haste * 1.25, 8.0);
	}
	if (Pressed(EKeys::MouseScrollDown))
	{
		Visit.Haste = FMath::Max(Visit.Haste / 1.25, 0.125);
	}
}

/** Drag with the mouse, or turn with the arrow keys. */
void AHbwTraveller::Look(double Seconds)
{
	FHbwVisit& Visit = Explorer->Visit;
	const FVector2D Now = FSlateApplication::Get().GetCursorPos();
	const bool bDown = Held(EKeys::LeftMouseButton) || Held(EKeys::RightMouseButton);
	if (bDown && bDragging)
	{
		Visit.Heading += (Now.X - Mouse.X) * DegreesPerPixel;
		Visit.Tilt -= (Now.Y - Mouse.Y) * DegreesPerPixel;
	}
	bDragging = bDown;
	Mouse = Now;
	Visit.Heading += ((Held(EKeys::Right) ? 1 : 0) - (Held(EKeys::Left) ? 1 : 0)) * TurnDps * Seconds;
	Visit.Heading = FMath::Fmod(Visit.Heading + 360, 360.0);
	Visit.Tilt = FMath::Clamp(Visit.Tilt, -85.0, 85.0);
}

FVector2D AHbwTraveller::Steps() const
{
	const double Forward = (Held(EKeys::W) || Held(EKeys::Up) ? 1 : 0) - (Held(EKeys::S) || Held(EKeys::Down) ? 1 : 0);
	const double Right = (Held(EKeys::D) ? 1 : 0) - (Held(EKeys::A) ? 1 : 0);
	return FVector2D(Forward, Right).GetSafeNormal();
}

void AHbwTraveller::Walk(double Seconds)
{
	FHbwVisit& Visit = Explorer->Visit;
	if (Visit.bHeld)
	{
		return;
	}
	const FVector2D Step = Steps();
	const bool bRun = Held(EKeys::LeftShift) || Held(EKeys::RightShift), bScene = Explorer->Playing() != nullptr;
	const double Metres = (bScene ? (bRun ? SceneRunMps : SceneWalkMps) : (bRun ? RunMps : WalkMps)) * Visit.Haste * Seconds;
	const FVector2D Front = Ahead(Visit.Heading), Side(Front.Y, -Front.X);
	const int32 Parts = FMath::Max(1, FMath::CeilToInt32(Metres / (bScene ? 0.1 : 0.25)));  // well under a body, or a fast visitor comes out behind a thin wall
	// Also while standing still: somebody who lands on a house must not stay in it. A zero step then goes once.
	for (int32 K = 0; K < (Step.IsZero() ? 1 : Parts); ++K)
	{
		Visit.At = Explorer->Ground.KeepInside(Explorer->Ground.PushOut(Visit.At, Visit.At + (Front * Step.X + Side * Step.Y) * Metres / Parts, bScene ? SlimM : BodyM));
	}
	const double Wanted = Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + EyesM;
	// Down from the air in about a second; on the ground, soft over every step.
	Visit.Up = Visit.Up < Wanted - 3 ? Wanted : Ease(Visit.Up, Wanted, Seconds, Visit.Up > Wanted + 3 ? 3.0 : 12.0);
	Visit.Up = FMath::Max(Visit.Up, Wanted - 0.5);
}

void AHbwTraveller::Fly(double Seconds)
{
	FHbwVisit& Visit = Explorer->Visit;
	const FVector2D Step = Steps();
	const double Lift = (Held(EKeys::E) || Held(EKeys::SpaceBar) ? 1 : 0) - (Held(EKeys::Q) ? 1 : 0);
	const double Ground = Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y);
	// The higher up, the faster: near a house slowly, over the hills quickly.
	const double Speed = FMath::Clamp((Visit.Up - Ground) * 0.9, 12.0, 4000.0) * Visit.Haste * (Held(EKeys::LeftShift) || Held(EKeys::RightShift) ? 3 : 1);
	const FVector2D Front = Ahead(Visit.Heading), Side(Front.Y, -Front.X);
	const double Tilt = FMath::DegreesToRadians(Visit.Tilt);
	Visit.At = Explorer->Ground.KeepInside(Visit.At + (Front * Step.X * FMath::Cos(Tilt) + Side * Step.Y) * Speed * Seconds);
	Visit.Up += (Step.X * FMath::Sin(Tilt) + Lift * 0.6) * Speed * Seconds;
	const double Floor = Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + 12;  // above the roofs
	Visit.Up = FMath::Clamp(Visit.Up < Floor ? Ease(Visit.Up, Floor, Seconds, 4.0) : Visit.Up, Floor - 11, Floor + 30000);
}

void AHbwTraveller::FollowRoad(double Seconds)
{
	FHbwVisit& Visit = Explorer->Visit;
	if (!Steps().IsZero())
	{
		Explorer->SetMode(EHbwMode::Fly);
		return;
	}
	const TArray<FVector2D>& Road = Explorer->Ground.Roads[Visit.Road];
	const double Gap = FVector2D::Distance(Road[0], Road[1]), Long = Gap * (Road.Num() - 1);
	const auto At = [&Road, Gap, Long](double Along)
	{
		const double K = FMath::Clamp(Along, 0.0, Long) / Gap;
		const int32 I = FMath::Min(int32(K), Road.Num() - 2);
		return FMath::Lerp(Road[I], Road[I + 1], K - I);
	};
	Visit.AlongRoadM = FMath::Min(Visit.AlongRoadM + RoadMps * Visit.Haste * Seconds, Long);
	const FVector2D To = At(Visit.AlongRoadM), Next = At(Visit.AlongRoadM + 500);
	const bool bFar = FVector2D::Distance(To, Visit.At) > UHbwExplorer::FarM;
	Visit.At = bFar ? To : FMath::Lerp(Visit.At, To, 1 - FMath::Exp(-1.2 * Seconds));

	double Highest = -1000;
	for (double Further = 0; Further <= 600; Further += 60)  // rise before a hill, not in it
	{
		const FVector2D Point = At(Visit.AlongRoadM + Further);
		Highest = FMath::Max(Highest, Explorer->Ground.HeightAt(Point.X, Point.Y));
	}
	const double Wanted = FMath::Max(Highest, Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y)) + RoadUpM;
	Visit.Up = bFar ? Wanted : FMath::Max(Ease(Visit.Up, Wanted, Seconds, 0.8), Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + 12);
	if (!bDragging && Visit.AlongRoadM < Long - 500)
	{
		const FVector2D Way = Next - Visit.At;
		const double Heading = FMath::RadiansToDegrees(FMath::Atan2(Way.X, Way.Y));
		Visit.Heading = bFar ? Heading : EaseAngle(Visit.Heading, Heading, Seconds, 0.7);
		Visit.Tilt = bFar ? -9 : Ease(Visit.Tilt, -9, Seconds, 0.7);
	}
	if (Visit.AlongRoadM >= Long && FVector2D::Distance(To, Visit.At) < 2)
	{
		Explorer->SetMode(EHbwMode::Fly);  // at the end the visitor hangs still over the last village
	}
}

/** Keeps the visitor of a scene near it. */
void AHbwTraveller::StayNear()
{
	const FHbwMoment* Moment = Explorer->Playing();
	if (!Moment)
	{
		return;
	}
	const FVector2D Away = Explorer->Visit.At - Moment->At;
	Explorer->Visit.At = Moment->At + Away.GetClampedToMaxSize(SceneM);
}

/** The map has north up, and Unreal has y to the south. */
void AHbwTraveller::Place()
{
	const FHbwVisit& Visit = Explorer->Visit;
	const double Up = FMath::Max(Visit.Up, Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + 1);
	SetActorLocationAndRotation(FVector(Visit.At.X, -Visit.At.Y, Up) * 100, FRotator(Visit.Tilt, Visit.Heading - 90, 0));
	Camera->SetConstraintAspectRatio(false);
}

void AHbwTraveller::TurnSun()
{
	if (!Sun.IsValid())
	{
		return;
	}
	const double Away = FVector2D::Distance(Explorer->Visit.At, Explorer->TempleAt);
	const double Share = FMath::SmoothStep(0.0, 1.0, (AfternoonM - Away) / (AfternoonM - MorningM));
	if (Share == Morning)
	{
		return;  // a sun that stands still keeps its shadows
	}
	Morning = Share;
	Sun->SetActorRotation(FRotator(FMath::Lerp(Afternoon.Pitch, MorningSun.Pitch, Share) - NoonDeg * FMath::Sin(UE_DOUBLE_PI * Share),
		Afternoon.Yaw + FMath::FindDeltaAngleDegrees(Afternoon.Yaw, MorningSun.Yaw) * Share, 0));
}

void AHbwTraveller::OpenEyes(double Seconds)
{
	if (!Settings.IsValid())
	{
		return;
	}
	Shade = Ease(Shade, Explorer->InPortico() ? 1 : 0, Seconds, 2.5);
	Settings->Settings.AutoExposureBias = float(Bright + ShadeStops * Shade);
}

/** Draws fewer dots than a large screen has and scales the picture up, so that it stays smooth. */
void AHbwTraveller::FitPicture()
{
	FVector2D Size;
	GetWorld()->GetGameViewport()->GetViewportSize(Size);
	const FIntPoint Now(FMath::RoundToInt32(Size.X), FMath::RoundToInt32(Size.Y));
	if (Now == Picture || Now.Y < 1)
	{
		return;
	}
	Picture = Now;
	const double Lines = Explorer->IsStorybook() ? 720 : 600;
	static IConsoleVariable* Percentage = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	Percentage->Set(float(FMath::Clamp(100 * Lines / Now.Y, 25.0, 100.0)), ECVF_SetByGameSetting);
}
