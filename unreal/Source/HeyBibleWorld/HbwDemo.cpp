#include "HbwDemo.h"

#include "Camera/CameraComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "AudioMixerBlueprintLibrary.h"
#include "HbwExplorer.h"
#include "HeyBibleWorld.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"
#include "Widgets/SWindow.h"

bool UHbwDemo::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	FString Script;
	return FParse::Value(FCommandLine::Get(), TEXT("HbwDemo="), Script);
#endif
}

void UHbwDemo::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Collection.InitializeDependency<UHbwExplorer>();
	FString Script, Text;
	FParse::Value(FCommandLine::Get(), TEXT("HbwDemo="), Script);
	TArray<TSharedPtr<FJsonValue>> Read;
	if (!FFileHelper::LoadFileToString(Text, *Script) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Read))
	{
		UE_LOG(LogHbw, Error, TEXT("Cannot read the demo script %s."), *Script);
		return;
	}
	Folder = FPaths::GetPath(Script);
	for (const TSharedPtr<FJsonValue>& Value : Read)
	{
		Steps.Add(Value->AsObject());
	}
	Ticking = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UHbwDemo::Step));
}

void UHbwDemo::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticking);
	Super::Deinitialize();
}

/** One line in notes.txt beside the script. */
void UHbwDemo::Note(const FString& Line)
{
	UE_LOG(LogHbw, Display, TEXT("Demo: %s"), *Line);
	FFileHelper::SaveStringToFile(Line + LINE_TERMINATOR, *(Folder / TEXT("notes.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
}

bool UHbwDemo::Step(float Seconds)
{
	const UWorld* World = GetGameInstance()->GetWorld();
	if (!World || !World->HasBegunPlay() || !World->GetFirstPlayerController())
	{
		return true;
	}
	Now += World->GetDeltaSeconds();  // the level's own time, so that a run for the pictures and one for the sound agree
	const double Real = FPlatformTime::Seconds();
	if (bMeasuring && LastReal > 0)
	{
		FrameMs.Add((Real - LastReal) * 1000);
	}
	LastReal = Real;
	Turn(Seconds);
	while (Next < Steps.Num() && Steps[Next]->GetNumberField(TEXT("t")) <= Now)
	{
		Do(*Steps[Next++]);
	}
	if (bFilming)
	{
		FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("frames/%05d.png"), Frame++), true, false);
	}
	return true;
}

void UHbwDemo::Turn(double Seconds)
{
	if (TurnLeft <= 0)
	{
		return;
	}
	TurnLeft = FMath::Max(0.0, TurnLeft - Seconds);
	const double Part = FMath::SmoothStep(0.0, 1.0, 1 - TurnLeft / TurnLong);
	FHbwVisit& Visit = GetGameInstance()->GetSubsystem<UHbwExplorer>()->Visit;
	Visit.Heading = FMath::Fmod(TurnFrom.X + FMath::FindDeltaAngleDegrees(TurnFrom.X, TurnTo.X) * Part + 720, 360.0);
	Visit.Tilt = FMath::Lerp(TurnFrom.Y, TurnTo.Y, Part);
}

/** A click as the mouse makes it, at a part (0 to 1) of the window's width and height. */
void UHbwDemo::Click(const FVector2D& At)
{
	FSlateApplication& Slate = FSlateApplication::Get();
	const TSharedPtr<SWindow> Window = GetGameInstance()->GetWorld()->GetGameViewport()->GetWindow();
	if (!Window)
	{
		Note(TEXT("no window to click in"));
		return;
	}
	const FSlateRect Room = Window->GetClientRectInScreen();
	const FVector2D Spot = FVector2D(Room.Left, Room.Top) + At * FVector2D(Room.Right - Room.Left, Room.Bottom - Room.Top);
	Slate.SetCursorPos(Spot);
	const auto Event = [&Spot](const TSet<FKey>& Down) { return FPointerEvent(0, FSlateApplication::CursorPointerIndex, Spot, Spot, Down, EKeys::LeftMouseButton, 0, FModifierKeysState()); };
	Slate.ProcessMouseMoveEvent(Event({}));
	Slate.ProcessMouseButtonDownEvent(Window->GetNativeWindow(), Event({EKeys::LeftMouseButton}));
	Slate.ProcessMouseButtonUpEvent(Event({}));
}

void UHbwDemo::Do(const FJsonObject& What)
{
	UHbwExplorer* Explorer = GetGameInstance()->GetSubsystem<UHbwExplorer>();
	FHbwVisit& Visit = Explorer->Visit;
	const FString Kind = What.GetStringField(TEXT("do"));
	const auto Press = [this](const FString& Name, bool bDown)
	{
		GetGameInstance()->GetWorld()->GetFirstPlayerController()->InputKey(FInputKeyEventArgs::CreateSimulated(FKey(*Name), bDown ? IE_Pressed : IE_Released, bDown ? 1.0f : 0.0f));
	};
	if (Kind == TEXT("down") || Kind == TEXT("up"))
	{
		Press(What.GetStringField(TEXT("key")), Kind == TEXT("down"));
		return;
	}
	if (Kind == TEXT("click"))
	{
		Click(FVector2D(What.GetNumberField(TEXT("x")), What.GetNumberField(TEXT("y"))));
		return;
	}
	if (Kind == TEXT("cursor"))
	{
		FSlateApplication::Get().SetCursorPos(FSlateApplication::Get().GetCursorPos() + FVector2D(What.GetNumberField(TEXT("dx")), What.GetNumberField(TEXT("dy"))));
		return;
	}
	if (Kind == TEXT("turn"))
	{
		TurnLong = TurnLeft = FMath::Max(0.001, What.GetNumberField(TEXT("over")));
		TurnFrom = FVector2D(Visit.Heading, Visit.Tilt);
		TurnTo = FVector2D(What.GetNumberField(TEXT("heading")), What.GetNumberField(TEXT("tilt")));
		return;
	}
	if (Kind == TEXT("stand"))
	{
		Visit.At = FVector2D(What.GetNumberField(TEXT("x")), What.GetNumberField(TEXT("y")));
		Visit.Up = Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + What.GetNumberField(TEXT("above"));
		Visit.Mode = What.GetNumberField(TEXT("above")) > 5 ? EHbwMode::Fly : EHbwMode::Walk;
		Visit.Heading = What.GetNumberField(TEXT("heading"));
		Visit.Tilt = What.GetNumberField(TEXT("tilt"));
		return;
	}
	if (Kind == TEXT("go") || Kind == TEXT("read"))
	{
		const FString Id = What.GetStringField(TEXT("place"));
		const int32 Index = Explorer->Places.IndexOfByPredicate([&Id](const FHbwPlace& Place) { return Place.Id == Id; });
		if (Index == INDEX_NONE)
		{
			Note(FString::Printf(TEXT("no place %s"), *Id));
			return;
		}
		if (Kind == TEXT("read"))
		{
			Visit.Reading = Index;
			return;
		}
		Explorer->GoTo(Index);
		return;
	}
	if (Kind == TEXT("enter"))
	{
		const FString Id = What.GetStringField(TEXT("scene"));
		const int32 Index = Explorer->Moments.IndexOfByPredicate([&Id](const FHbwMoment& Moment) { return Moment.Id == Id; });
		if (Index == INDEX_NONE)
		{
			Note(FString::Printf(TEXT("no scene %s"), *Id));
			return;
		}
		Explorer->EnterMoment(Index);
		return;
	}
	if (Kind == TEXT("clock"))
	{
		Visit.Clock = What.GetNumberField(TEXT("at"));
		Visit.bPlaying = What.GetBoolField(TEXT("play"));
		return;
	}
	if (Kind == TEXT("onstage"))
	{
		const FHbwMoment* Moment = Explorer->Playing();
		if (!Moment)
		{
			Note(TEXT("onstage: there is no scene"));
			return;
		}
		// Metres right of and forward from the viewpoint, and degrees from the way it looks.
		const double Angle = FMath::DegreesToRadians(Moment->Heading), Right = What.GetNumberField(TEXT("right")), Ahead = What.GetNumberField(TEXT("ahead"));
		Visit.At = Moment->At + FVector2D(FMath::Cos(Angle), -FMath::Sin(Angle)) * Right + FVector2D(FMath::Sin(Angle), FMath::Cos(Angle)) * Ahead;
		double Eyes = 1.65;
		Visit.bHeld = What.TryGetNumberField(TEXT("up"), Eyes);
		Visit.Up = Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y) + Eyes;
		Visit.Heading = Moment->Heading + What.GetNumberField(TEXT("turn"));
		Visit.Tilt = What.GetNumberField(TEXT("tilt"));
		return;
	}
	if (Kind == TEXT("lens"))
	{
		// How wide the picture is, in degrees. A new level starts with the usual lens again.
		const APlayerController* Player = GetGameInstance()->GetFirstLocalPlayerController();
		const APawn* Pawn = Player ? Player->GetPawn() : nullptr;
		UCameraComponent* Camera = Pawn ? Pawn->FindComponentByClass<UCameraComponent>() : nullptr;
		if (!Camera)
		{
			Note(TEXT("lens: there is no camera"));
			return;
		}
		Camera->SetFieldOfView(What.GetNumberField(TEXT("degrees")));
		return;
	}
	if (Kind == TEXT("console"))
	{
		GEngine->Exec(GetGameInstance()->GetWorld(), *What.GetStringField(TEXT("line")));
		return;
	}
	if (Kind == TEXT("shot"))
	{
		FScreenshotRequest::RequestScreenshot(Folder / What.GetStringField(TEXT("name")) + TEXT(".png"), true, false);
		return;
	}
	if (Kind == TEXT("film"))
	{
		const bool bOn = What.GetBoolField(TEXT("on"));
		Note(FString::Printf(TEXT("film %s at %.3f s of the level"), bOn ? TEXT("on") : TEXT("off"), GetGameInstance()->GetWorld()->GetTimeSeconds()));
		if (!FParse::Param(FCommandLine::Get(), TEXT("HbwRecord")))
		{
			bFilming = bOn;
			return;
		}
		// A film is drawn slower than it plays, and sound cannot wait for it. So the same script runs again, in real time, for the sound.
		// The engine only writes to Saved/BouncedWavFiles.
		if (bOn)
		{
			UAudioMixerBlueprintLibrary::StartRecordingOutput(GetGameInstance()->GetWorld(), 0);
			return;
		}
		UAudioMixerBlueprintLibrary::StopRecordingOutput(GetGameInstance()->GetWorld(), EAudioRecordingExportType::WavFile, FString::Printf(TEXT("%03d"), Frame++), FPaths::GetBaseFilename(Folder));
		return;
	}
	if (Kind == TEXT("measure"))
	{
		bMeasuring = What.GetBoolField(TEXT("on"));
		if (!bMeasuring)
		{
			FrameMs.Sort();
			const double Median = FrameMs.Num() ? FrameMs[FrameMs.Num() / 2] : 0, Slow = FrameMs.Num() ? FrameMs[FrameMs.Num() * 95 / 100] : 0;
			Note(FString::Printf(TEXT("%s: %d frames, median %.1f ms, 95th %.1f ms, worst %.0f ms"), *What.GetStringField(TEXT("name")), FrameMs.Num(), Median, Slow, FrameMs.Num() ? FrameMs.Last() : 0));
			FrameMs.Reset();
		}
		return;
	}
	if (Kind == TEXT("note"))
	{
		double Metres = 0;
		const int32 Near = Explorer->Nearest(Metres);
		Note(FString::Printf(TEXT("%s: %s, mode %d, at %.1f %.1f, up %.1f, above ground %.1f, heading %.0f, tilt %.0f, %.0f m from %s, panel %d, scene %d at %.2f s"), *What.GetStringField(TEXT("name")),
			*GetGameInstance()->GetWorld()->GetMapName(), int32(Visit.Mode), Visit.At.X, Visit.At.Y, Visit.Up, Visit.Up - Explorer->Ground.HeightAt(Visit.At.X, Visit.At.Y), Visit.Heading, Visit.Tilt, Metres, *Explorer->Places[Near].Id, Visit.Reading, Visit.Moment, Visit.Clock));
		return;
	}
	if (Kind == TEXT("quit"))
	{
		FPlatformMisc::RequestExit(false);
		return;
	}
	Note(FString::Printf(TEXT("unknown step \"%s\""), *Kind));
}
