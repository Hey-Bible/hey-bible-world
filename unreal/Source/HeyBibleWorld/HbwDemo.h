#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "HbwDemo.generated.h"

class FJsonObject;

/**
 * Plays a script of real key presses, clicks and drags, and takes pictures. It is how the app is checked and filmed without a hand
 * on the mouse. It is there only with -HbwDemo=<script.json> on the command line, and never in a shipping build.
 * The steps are described in docs/unreal.md.
 */
UCLASS()
class UHbwDemo : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

private:
	bool Step(float Seconds);
	void Do(const FJsonObject& What);
	void Click(const FVector2D& At);
	void Note(const FString& Line);
	void Turn(double Seconds);

	FTSTicker::FDelegateHandle Ticking;
	TArray<TSharedPtr<FJsonObject>> Steps;
	FString Folder;
	int32 Next = 0;
	double Now = 0;

	bool bFilming = false;
	int32 Frame = 0;

	bool bMeasuring = false;
	double LastReal = 0;
	TArray<double> FrameMs;

	/** A turn of the head that is under way. */
	double TurnLeft = 0, TurnLong = 0;
	FVector2D TurnFrom = FVector2D::ZeroVector, TurnTo = FVector2D::ZeroVector;
};
