#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class APlayerController;
class UHbwExplorer;
struct FHbwPosition;

/** Everything drawn over the land: the names of the places, the buttons, and the panel that says what we know. */
class SHbwOverlay : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SHbwOverlay) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UHbwExplorer>, Explorer)
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, Player)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual void Tick(const FGeometry& Geometry, const double Now, const float Seconds) override;

private:
	TSharedRef<SWidget> Labels();
	TSharedRef<SWidget> Bar();
	TSharedRef<SWidget> GoList();
	TSharedRef<SWidget> Panel();
	TSharedRef<SWidget> Veil() const;
	TSharedRef<SWidget> Position(const FHbwPosition& Position, bool bOther) const;
	/** `Fill` is how solid the button is while nothing points at it. */
	TSharedRef<SWidget> Button(const TAttribute<FText>& Words, TFunction<void()> Do, TAttribute<bool> Chosen = false, float Fill = 1) const;
	void FillPanel();
	FText Where() const;

	struct FLabel
	{
		FVector2D At = FVector2D::ZeroVector;
		bool bShown = false;
	};

	TWeakObjectPtr<UHbwExplorer> Explorer;
	TWeakObjectPtr<APlayerController> Player;
	TArray<FLabel> Spots;
	TSharedPtr<class SVerticalBox> PanelBody;
	TSharedPtr<class SScrollBox> PanelScroll;
	int32 Shown = INDEX_NONE;
	/** Frames since the panel was filled. Its lines find their place in the first few, and are hidden until then. */
	int32 Settled = 0;
	bool bGoListOpen = false;
};
