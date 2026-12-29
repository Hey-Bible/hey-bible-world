#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class APlayerController;
class UHbwExplorer;
struct FHbwPosition;

/** Everything drawn over the land: the names of the places, the buttons, and the page that says what we know. */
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
	TSharedRef<SWidget> Page();
	TSharedRef<SWidget> Help();
	void ToggleGoList();
	void MovePage(const FGeometry& Geometry, float Seconds);
	TSharedRef<SWidget> Veil() const;
	TSharedRef<SWidget> Position(const FHbwPosition& Position, bool bOther) const;
	/** `Fill` is how solid the button is while nothing points at it. */
	TSharedRef<SWidget> Button(const TAttribute<FText>& Words, TFunction<void()> Do, TAttribute<bool> Chosen = false, float Fill = 1) const;
	void FillPage();
	FText Where() const;

	struct FLabel
	{
		FVector2D At = FVector2D::ZeroVector;
		bool bShown = false;
	};

	TWeakObjectPtr<UHbwExplorer> Explorer;
	TWeakObjectPtr<APlayerController> Player;
	TArray<FLabel> Spots;
	TSharedPtr<SWidget> BarSheet;
	TSharedPtr<SWidget> InfoButton;
	TSharedPtr<SWidget> HelpLine;
	/** The left column says what the place is, the right one what we know of it. */
	TSharedPtr<class SVerticalBox> PageAbout;
	TSharedPtr<class SVerticalBox> PageClaims;
	TSharedPtr<class SScrollBox> PageScroll;
	int32 Shown = INDEX_NONE;
	/** From 0, a round button, to 1, the open page. */
	float Open = 0;
	FVector2D PageSize = FVector2D::ZeroVector;
	/** Frames since the page was open and filled. Its lines find their place in the first few, and are hidden until then. */
	int32 Settled = 0;
	/** Seconds for which the line of help still shows, and the mode that it is about. */
	float HelpLeft = 0;
	int32 HelpMode = INDEX_NONE;
	bool bGoListOpen = false;
};
