#include "HbwOverlay.h"

#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "HbwExplorer.h"
#include "HeyBibleWorld.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/Paths.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "Hbw"

namespace
{
	const FLinearColor Paper(FColor(0xF8, 0xF0, 0xDF));
	const FLinearColor PaperDeep(FColor(0xE3, 0xD0, 0xAE));
	const FLinearColor Ink(FColor(0x33, 0x24, 0x1F));
	const FLinearColor InkSoft(FColor(0x57, 0x45, 0x3A));
	const FLinearColor Clay(FColor(0x98, 0x50, 0x32));
	constexpr float EdgeGap = 20;  // from the edge of the screen
	constexpr float BarHigh = 54;
	constexpr float BarFill = 0.5f;  // how much of the land the paper hides; the page hides more, because people read in it
	constexpr float PageFill = 0.82f;
	constexpr float InfoWide = BarHigh;  // the round button that the page folds into
	constexpr float RowGap = 10;  // between the bar and the round button
	constexpr float UnderRow = 12;  // between the row and what opens under it
	constexpr float LabelHigh = 40;
	constexpr float PageMoveS = 0.28f;
	constexpr float ButtonFill = 0.45f;
	constexpr float AlwaysM = 1200;  // the name of the village you are at shows even from behind a hill
	constexpr float FarM = 45000;  // names further away than this are not shown

	FSlateFontInfo Font(const char* Weight, int32 Size)
	{
		return FCoreStyle::GetDefaultFontStyle(Weight, Size);
	}

	/** Unreal's own fonts have no Hebrew letters. Times on the Mac has them with their vowels, and ancient Greek with its accents. */
	FSlateFontInfo OriginalFont(int32 Size)
	{
		static const FString Times = TEXT("/System/Library/Fonts/Supplemental/Times New Roman.ttf");
		static const bool bThere = FPaths::FileExists(Times);
		if (!bThere)
		{
			UE_LOG(LogHbw, Warning, TEXT("%s is missing, so Hebrew names cannot be drawn."), *Times);
			return Font("Regular", Size);
		}
		return FSlateFontInfo(Times, Size);
	}

	const FSlateBrush* Box(const FLinearColor& Colour, float Round)
	{
		// Brushes must outlive the widgets that draw them.
		static TMap<TPair<uint32, int32>, TUniquePtr<FSlateRoundedBoxBrush>> Made;
		TUniquePtr<FSlateRoundedBoxBrush>& Brush = Made.FindOrAdd({Colour.ToFColor(true).ToPackedARGB(), int32(Round)});
		if (!Brush)
		{
			Brush = MakeUnique<FSlateRoundedBoxBrush>(Colour, Round);
		}
		return Brush.Get();
	}

	const FButtonStyle& BareButton()
	{
		static const FButtonStyle Style = FButtonStyle()
			.SetNormal(FSlateNoResource()).SetHovered(FSlateNoResource()).SetPressed(FSlateNoResource()).SetDisabled(FSlateNoResource())
			.SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0, 1, 0, -1));
		return Style;
	}

	TSharedRef<STextBlock> Words(const FText& Text, const char* Weight, int32 Size, const FLinearColor& Colour)
	{
		return SNew(STextBlock).Text(Text).Font(Font(Weight, Size)).ColorAndOpacity(Colour).AutoWrapText(true).LineHeightPercentage(1.08f);
	}

	/** A sheet of thin paper: the land shines through, blurred, so that words on it stay easy to read. */
	TSharedRef<SWidget> Sheet(float Fill, float Round, const FMargin& Padding, const TSharedRef<SWidget>& Content)
	{
		return SNew(SBackgroundBlur).BlurStrength(14).CornerRadius(FVector4(Round, Round, Round, Round)).Padding(0)
		[
			SNew(SBorder).BorderImage(Box(Paper.CopyWithNewOpacity(Fill), Round)).Padding(Padding).VAlign(VAlign_Center)[Content]
		];
	}

	TSharedRef<SWidget> RoundButton(const TSharedRef<SWidget>& Sign, TFunction<void()> Do)
	{
		return SNew(SButton).ButtonStyle(&BareButton()).ContentPadding(0).IsFocusable(false).Cursor(EMouseCursor::Hand).HAlign(HAlign_Center).VAlign(VAlign_Center)
			.OnClicked_Lambda([Do]
			{
				Do();
				return FReply::Handled();
			})
			[
				Sign
			];
	}

	/** Without the shadows at its ends, which look like a scroll bar lying across the page. */
	const FScrollBoxStyle& PlainScroll()
	{
		static const FScrollBoxStyle Style = FScrollBoxStyle(FCoreStyle::Get().GetWidgetStyle<FScrollBoxStyle>("ScrollBox"))
			.SetTopShadowBrush(FSlateNoResource()).SetBottomShadowBrush(FSlateNoResource())
			.SetLeftShadowBrush(FSlateNoResource()).SetRightShadowBrush(FSlateNoResource());
		return Style;
	}

	struct FSure
	{
		FText Words;
		FLinearColor Colour;
	};

	/** The four levels of docs/validation.md, in words for a visitor. */
	FSure HowSure(const FString& Confidence)
	{
		if (Confidence == TEXT("high"))
		{
			return {LOCTEXT("High", "Well supported"), FLinearColor(FColor(0x4F, 0x7A, 0x4A))};
		}
		if (Confidence == TEXT("medium"))
		{
			return {LOCTEXT("Medium", "Most scholars think so"), FLinearColor(FColor(0x9A, 0x74, 0x1E))};
		}
		if (Confidence == TEXT("low"))
		{
			return {LOCTEXT("Low", "One source, or a tradition"), FLinearColor(FColor(0xA8, 0x5A, 0x2A))};
		}
		return {LOCTEXT("Disputed", "Scholars disagree"), FLinearColor(FColor(0x9B, 0x3B, 0x45))};
	}
}

void SHbwOverlay::Construct(const FArguments& Args)
{
	Explorer = Args._Explorer;
	Player = Args._Player;
	SetVisibility(EVisibility::SelfHitTestInvisible);
	if (!Explorer->bLoaded)
	{
		ChildSlot.HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBorder).BorderImage(Box(Paper, 12)).Padding(28)
			[
				Words(LOCTEXT("NoData", "The data of the places is missing. See \"Build the app\" in docs/unreal.md."), "Regular", 16, Ink)
			]
		];
		return;
	}
	Spots.SetNum(Explorer->Places.Num());
	ChildSlot
	[
		SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
		+ SOverlay::Slot()[Labels()]
		+ SOverlay::Slot()[Veil()]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(EdgeGap)[Page()]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(EdgeGap)[Bar()]
	];
}

/** The keys, at the foot of the page, where they stay while the text above them scrolls. The way you move now is marked. */
TSharedRef<SWidget> SHbwOverlay::Controls()
{
	const TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
	const auto KeyRow = [](const FText& Name, const TAttribute<FSlateColor>& Colour, const FText& Keys)
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(130)[SNew(STextBlock).Text(Name).Font(Font("Bold", 13)).ColorAndOpacity(Colour)]
			]
			+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Words(Keys, "Regular", 13, Ink)];
	};
	const auto Add = [this, &Rows, &KeyRow](EHbwMode Mode, const FText& Name, const FText& Keys)
	{
		const auto Colour = TAttribute<FSlateColor>::CreateLambda([this, Mode] { return FSlateColor(Explorer.IsValid() && Explorer->Visit.Mode == Mode ? Clay : Ink); });
		Rows->AddSlot().AutoHeight().Padding(0, 3)[KeyRow(Name, Colour, Keys)];
	};
	Add(EHbwMode::Walk, LOCTEXT("KeysWalkName", "Walking"), LOCTEXT("KeysWalk", "W A S D or arrows to walk  ·  Shift to run  ·  Drag to look  ·  F to fly"));
	Add(EHbwMode::Fly, LOCTEXT("KeysFlyName", "Flying"), LOCTEXT("KeysFly", "W A S D to fly  ·  E up, Q down  ·  Shift faster  ·  Drag to look  ·  F to land"));
	Add(EHbwMode::Road, LOCTEXT("KeysRoadName", "On a road"), LOCTEXT("KeysRoad", "Mouse wheel for speed  ·  Drag to look  ·  W to leave the road  ·  F to land"));
	Rows->AddSlot().AutoHeight().Padding(0, 3)[KeyRow(LOCTEXT("KeysSoundName", "Sound"), FSlateColor(Ink), LOCTEXT("KeysSound", "M to turn it off or on"))];
	if (Explorer->Playing())
	{
		Rows->AddSlot().AutoHeight().Padding(0, 3)[KeyRow(LOCTEXT("KeysSceneName", "The scene"), FSlateColor(Ink), LOCTEXT("KeysScene", "P to stop it or let it go on  ·  R to play it again"))];
	}
	return SNew(SBorder).BorderImage(Box(PaperDeep.CopyWithNewOpacity(0.6f), 10)).Padding(FMargin(16, 10))[Rows];
}

TSharedRef<SWidget> SHbwOverlay::Button(const TAttribute<FText>& Text, TFunction<void()> Do, TAttribute<bool> Chosen, float Fill) const
{
	const TSharedRef<SButton> Made = SNew(SButton).ButtonStyle(&BareButton()).ContentPadding(0).IsFocusable(false).Cursor(EMouseCursor::Hand)
		.OnClicked_Lambda([Do]
		{
			Do();
			return FReply::Handled();
		});
	const TWeakPtr<SButton> Self = Made;  // a strong pointer to itself would keep the button for ever
	Made->SetContent(SNew(SBorder).Padding(FMargin(14, 8))
		.BorderImage_Lambda([Chosen, Fill, Self]
		{
			const TSharedPtr<SButton> Here = Self.Pin();
			return Box(Chosen.Get() ? Clay : PaperDeep.CopyWithNewOpacity(Here && Here->IsHovered() ? 1.0f : Fill), 10);
		})
		[
			SNew(STextBlock).Text(Text).Font(Font("Bold", 13)).ColorAndOpacity_Lambda([Chosen] { return FSlateColor(Chosen.Get() ? Paper : Ink); })
		]);
	return Made;
}

FText SHbwOverlay::Where() const
{
	if (const FHbwMoment* Moment = Explorer.IsValid() ? Explorer->Playing() : nullptr)
	{
		return FText::FromString(Moment->Name);
	}
	double Metres = 0;
	const int32 Near = Explorer.IsValid() ? Explorer->Nearest(Metres) : INDEX_NONE;
	if (Near == INDEX_NONE)
	{
		return FText::GetEmpty();
	}
	const FText Name = FText::FromString(Explorer->Places[Near].Name);
	if (Metres < 900)
	{
		return Name;
	}
	FNumberFormattingOptions Digits;
	Digits.MaximumFractionalDigits = Metres < 9500 ? 1 : 0;
	return FText::Format(LOCTEXT("Away", "{0} km from {1}"), FText::AsNumber(Metres / 1000, &Digits), Name);
}

/** One row in the middle of the top edge: the bar and the round (i). Under it the list of places, while that is open. */
TSharedRef<SWidget> SHbwOverlay::Bar()
{
	const TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
	const auto Add = [this, &Row](const TAttribute<FText>& Text, TFunction<void()> Do, TFunction<bool()> Chosen, float Before = 8)
	{
		Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(Before, 0, 0, 0)
		[
			Button(Text, [this, Do]
			{
				bGoListOpen = false;
				Do();
			}, TAttribute<bool>::CreateLambda([this, Chosen] { return Explorer.IsValid() && Chosen(); }), ButtonFill)
		];
	};
	const auto Never = [] { return false; };
	// The width is fixed, or the whole row would move with every kilometre.
	Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
	[
		SNew(SBox).WidthOverride(270)
		[
			SNew(STextBlock).Text(this, &SHbwOverlay::Where).Font(Font("Bold", 15)).ColorAndOpacity(Ink).OverflowPolicy(ETextOverflowPolicy::Ellipsis)
		]
	];
	Add(LOCTEXT("Walk", "Walk"), [this] { Explorer->SetMode(EHbwMode::Walk); }, [this] { return Explorer->Visit.Mode == EHbwMode::Walk; }, 12);
	Add(LOCTEXT("Fly", "Fly"), [this] { Explorer->SetMode(EHbwMode::Fly); }, [this] { return Explorer->Visit.Mode == EHbwMode::Fly; });
	for (int32 K = 0; K < Explorer->Roads.Num(); ++K)
	{
		Add(FText::Format(LOCTEXT("Road", "{0}, {1} km"), FText::FromString(Explorer->Roads[K].Name), FText::AsNumber(FMath::RoundToInt(Explorer->Roads[K].Km))),
			[this, K] { Explorer->FollowRoad(K); }, [this, K] { return Explorer->Visit.Mode == EHbwMode::Road && Explorer->Visit.Road == K; });
	}
	Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(24, 0, 0, 0)
	[
		Button(LOCTEXT("Go", "Go to a place"), [this] { ToggleGoList(); }, TAttribute<bool>::CreateLambda([this] { return bGoListOpen; }), ButtonFill)
	];
	Add(TAttribute<FText>::CreateLambda([this] { return Explorer.IsValid() && Explorer->IsStorybook() ? LOCTEXT("ToReal", "Realistic look") : LOCTEXT("ToStory", "Storybook look"); }),
		[this] { Explorer->SwitchLook(); }, Never);
	Add(TAttribute<FText>::CreateLambda([this] { return Explorer.IsValid() && Explorer->bQuiet ? LOCTEXT("SoundOn", "Sound on") : LOCTEXT("SoundOff", "Sound off"); }),
		[this] { Explorer->bQuiet = !Explorer->bQuiet; }, Never);
	Add(LOCTEXT("Quit", "Quit"), [] { FPlatformMisc::RequestExit(false); }, Never);
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			SAssignNew(TopRow, SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBox).HeightOverride(BarHigh)[Sheet(BarFill, 16, FMargin(10, 0), Row)]
			]
			+ SHorizontalBox::Slot().AutoWidth().Padding(RowGap, 0, 0, 0)[Info()]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, UnderRow, 0, 0)
		[
			SNew(SBox).Visibility_Lambda([this] { return bGoListOpen ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })
			[
				Sheet(BarFill, 16, FMargin(12), GoList())
			]
		];
}

/** The round (i) beside the bar. It opens the page and folds it again, and is marked while the page is open. */
TSharedRef<SWidget> SHbwOverlay::Info()
{
	const auto IsOpen = [this] { return Explorer.IsValid() && Explorer->Visit.Reading != INDEX_NONE; };
	const TSharedRef<SWidget> Letter = SNew(STextBlock).Text(LOCTEXT("Info", "i")).Font(OriginalFont(24)).ColorAndOpacity_Lambda([IsOpen] { return FSlateColor(IsOpen() ? Paper : Ink); });
	const TSharedRef<SWidget> Press = RoundButton(Letter, [this]
	{
		bGoListOpen = false;
		Explorer->ToggleReading();
	});
	const TWeakPtr<SWidget> Self = Press;
	return SNew(SBox).WidthOverride(InfoWide).HeightOverride(InfoWide)
	[
		SNew(SBackgroundBlur).BlurStrength(14).Padding(0).CornerRadius(FVector4(InfoWide / 2, InfoWide / 2, InfoWide / 2, InfoWide / 2))
		[
			SNew(SBorder).Padding(0).BorderImage_Lambda([IsOpen, Self]
			{
				const TSharedPtr<SWidget> Here = Self.Pin();
				return Box(IsOpen() ? Clay : Paper.CopyWithNewOpacity(Here && Here->IsHovered() ? 0.95f : PageFill), InfoWide / 2);
			})
			[
				Press
			]
		]
	];
}

TSharedRef<SWidget> SHbwOverlay::GoList()
{
	const TSharedRef<SWrapBox> List = SNew(SWrapBox).PreferredSize(700).InnerSlotPadding(FVector2D(8, 8)).HAlign(HAlign_Center);
	for (int32 K = 0; K < Explorer->Places.Num(); ++K)
	{
		List->AddSlot()
		[
			Button(FText::FromString(Explorer->Places[K].Name), [this, K]
			{
				Explorer->GoTo(K);
				bGoListOpen = false;
			}, false, ButtonFill)
		];
	}
	const TSharedRef<SWrapBox> Scenes = SNew(SWrapBox).PreferredSize(700).InnerSlotPadding(FVector2D(8, 8)).HAlign(HAlign_Center);
	for (int32 K = 0; K < Explorer->Moments.Num(); ++K)
	{
		Scenes->AddSlot()[MomentButton(K)];
	}
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[List]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)[Scenes];
}

/** Takes the visitor into a scene. */
TSharedRef<SWidget> SHbwOverlay::MomentButton(int32 Index)
{
	return Button(FText::FromString(Explorer->Moments[Index].Name), [this, Index]
	{
		bGoListOpen = false;
		Explorer->EnterMoment(Index);
	}, TAttribute<bool>::CreateLambda([this, Index] { return Explorer.IsValid() && Explorer->Visit.Moment == Index; }), ButtonFill);
}

/** Paper over the land, which fades in the last part of a second. */
TSharedRef<SWidget> SHbwOverlay::Veil() const
{
	const auto Faded = [this](const FLinearColor& Colour) { return Colour.CopyWithNewOpacity(Explorer.IsValid() ? float(FMath::Clamp(Explorer->Visit.Veil / 0.6, 0.0, 1.0)) : 0.0f); };
	return SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).HAlign(HAlign_Center).VAlign(VAlign_Center)
		.Visibility_Lambda([this] { return Explorer.IsValid() && Explorer->Visit.Veil > 0 ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		.BorderBackgroundColor_Lambda([Faded] { return FSlateColor(Faded(Paper)); })
		[
			SNew(STextBlock).Font(Font("Bold", 28)).ColorAndOpacity_Lambda([Faded] { return FSlateColor(Faded(Ink)); }).Text(LOCTEXT("Drawing", "Drawing the land…"))
		];
}

TSharedRef<SWidget> SHbwOverlay::Labels()
{
	const TSharedRef<SConstraintCanvas> Canvas = SNew(SConstraintCanvas).Visibility(EVisibility::SelfHitTestInvisible);
	for (int32 K = 0; K < Explorer->Places.Num(); ++K)
	{
		Canvas->AddSlot()
			.Anchors(FAnchors(0, 0)).Alignment(FVector2D(0.5, 1)).AutoSize(true)
			.Offset_Lambda([this, K] { return FMargin(Spots[K].At.X, Spots[K].At.Y, 0, 0); })
			[
				SNew(SBox).Visibility_Lambda([this, K] { return Spots[K].bShown ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden; })
				[
					Button(FText::FromString(Explorer->Places[K].Name), [this, K] { Explorer->Visit.Reading = K; },
						TAttribute<bool>::CreateLambda([this, K] { return Explorer.IsValid() && Explorer->Visit.Reading == K; }))
				]
			];
	}
	return Canvas;
}

void SHbwOverlay::Tick(const FGeometry& Geometry, const double Now, const float Seconds)
{
	SCompoundWidget::Tick(Geometry, Now, Seconds);
	if (!Explorer.IsValid() || !Player.IsValid() || !Explorer->bLoaded)
	{
		return;
	}
	Explorer->Visit.Veil = FMath::Max(0.0, Explorer->Visit.Veil - FMath::Min(Seconds, 0.1f));  // a hitch does not count
	FVector2D Screen;
	Player->GetWorld()->GetGameViewport()->GetViewportSize(Screen);
	const FVector2D Size = Geometry.GetLocalSize();
	const double RowHalf = TopRow->GetTickSpaceGeometry().GetLocalSize().X / 2;
	TArray<FSlateRect> Taken;
	TArray<int32> Order;
	for (int32 K = 0; K < Spots.Num(); ++K)
	{
		Order.Add(K);
	}
	Order.Sort([this](int32 A, int32 B) { return FVector2D::DistSquared(Explorer->Places[A].At, Explorer->Visit.At) < FVector2D::DistSquared(Explorer->Places[B].At, Explorer->Visit.At); });
	for (const int32 K : Order)
	{
		const FHbwPlace& Place = Explorer->Places[K];
		const double Away = FVector2D::Distance(Place.At, Explorer->Visit.At);
		const double Up = Explorer->Ground.HeightAt(Place.At.X, Place.At.Y) + 14 + FMath::Min(Away * 0.07, 60.0) + Away * 0.015;  // above the houses, and above the temple
		FVector2D Point;
		FLabel& Spot = Spots[K];
		const bool bOwn = K == Explorer->TemplePlace && Explorer->InTemple();  // its name would hang before its front
		Spot.bShown = !Explorer->Playing() && !bOwn && Away < FarM && Screen.X > 0 && UGameplayStatics::ProjectWorldToScreen(Player.Get(), FVector(Place.At.X, -Place.At.Y, Up) * 100, Point);
		if (!Spot.bShown)
		{
			continue;
		}
		if (Away > AlwaysM && !Explorer->Ground.IsClear(FVector(Explorer->Visit.At, Explorer->Visit.Up), FVector(Place.At, Up)))
		{
			Spot.bShown = false;  // it lies behind a hill
			continue;
		}
		Spot.At = Point / Screen * Size;
		const float Half = 22 + 5.0f * Place.Name.Len();
		const bool bUnderRow = FMath::Abs(Spot.At.X - Size.X / 2) < RowHalf + Half;  // else only the edge of the screen is in the way
		Spot.At.Y = FMath::Max(Spot.At.Y, double(EdgeGap + LabelHigh + (bUnderRow ? BarHigh + 8 : 0)));
		if (Open > 0 && FMath::Abs(Spot.At.X - Size.X / 2) < PageSize.X / 2 + 60)
		{
			Spot.bShown = false;  // it would shine through the page as a smudge
			continue;
		}
		// Of two names in the same spot, the nearer place keeps its name.
		const FSlateRect Room(Spot.At.X - Half, Spot.At.Y - LabelHigh, Spot.At.X + Half, Spot.At.Y);
		Spot.bShown = !Taken.ContainsByPredicate([&Room](const FSlateRect& Other) { return FSlateRect::DoRectanglesIntersect(Room, Other); });
		if (Spot.bShown)
		{
			Taken.Add(Room);
		}
	}
	MovePage(Geometry, FMath::Min(Seconds, 0.1f));
}

void SHbwOverlay::ToggleGoList()
{
	bGoListOpen = !bGoListOpen;
	if (bGoListOpen)
	{
		Explorer->Visit.Reading = INDEX_NONE;  // the page and the list want the same place
	}
}

void SHbwOverlay::MovePage(const FGeometry& Geometry, float Seconds)
{
	const FHbwVisit& Visit = Explorer->Visit;
	PageSize = FVector2D(TopRow->GetTickSpaceGeometry().GetLocalSize().X, Geometry.GetLocalSize().Y - 2 * EdgeGap - BarHigh - UnderRow);
	Open = FMath::Clamp(Open + (Visit.Reading == INDEX_NONE ? -1 : 1) * Seconds / PageMoveS, 0.0f, 1.0f);
	++Settled;
	if (Shown != Visit.Reading)
	{
		bGoListOpen = bGoListOpen && Visit.Reading == INDEX_NONE;  // the list would lie over the page
		FillPage();
	}
	if (Shown == INDEX_NONE || Open < 1)
	{
		Settled = 0;
	}
	PageBody->SetRenderOpacity(FMath::Clamp((Settled - 2) / 8.0f, 0.0f, 1.0f));
}

/** The page grows out of the round (i), until it is as wide as the row and stands between the row and the bottom edge. */
TSharedRef<SWidget> SHbwOverlay::Page()
{
	const auto Between = [this](double Small, double Large) { return float(FMath::Lerp(Small, Large, double(FMath::SmoothStep(0.0f, 1.0f, Open)))); };
	const auto Round = [Between] { return Between(InfoWide / 2, 16); };
	const auto Written = TAttribute<EVisibility>::CreateLambda([this] { return Open >= 1 ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden; });
	// As wide as the row, so that the page keeps to the right, over the (i), while it grows.
	return SNew(SBox).HAlign(HAlign_Right).VAlign(VAlign_Top)
		.Visibility_Lambda([this] { return Open > 0 ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })
		.WidthOverride_Lambda([this] { return FOptionalSize(PageSize.X); })
		.Padding_Lambda([Between] { return FMargin(0, Between(0, BarHigh + UnderRow), 0, 0); })
	[
		SNew(SBox)
			.WidthOverride_Lambda([this, Between] { return FOptionalSize(Between(InfoWide, PageSize.X)); })
			.HeightOverride_Lambda([this, Between] { return FOptionalSize(Between(InfoWide, PageSize.Y)); })
		[
			SNew(SBackgroundBlur).BlurStrength(14).Padding(0).CornerRadius_Lambda([Round] { return FVector4(Round(), Round(), Round(), Round()); })
			[
				SNew(SBorder).Padding(0).BorderImage_Lambda([Round] { return Box(Paper.CopyWithNewOpacity(PageFill), Round()); })
				[
					SNew(SOverlay)
					+ SOverlay::Slot().Padding(FMargin(32, 26, 12, 20))
					[
						SAssignNew(PageBody, SVerticalBox).Visibility(Written)
						+ SVerticalBox::Slot().FillHeight(1)
						[
							SAssignNew(PageScroll, SScrollBox).Style(&PlainScroll()).ScrollBarThickness(FVector2D(6, 6))
							+ SScrollBox::Slot().Padding(0, 0, 58, 0)
							[
								SNew(SHorizontalBox)
								+ SHorizontalBox::Slot().FillWidth(0.4f).Padding(0, 0, 44, 0)[SAssignNew(PageAbout, SVerticalBox)]
								+ SHorizontalBox::Slot().FillWidth(0.6f)[SAssignNew(PageClaims, SVerticalBox)]
							]
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 20, 0)[Controls()]
					]
					+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0, 16, 26, 0)
					[
						SNew(SBox).WidthOverride(36).HeightOverride(36).Visibility(Written)
						[
							SNew(SBorder).Padding(0).BorderImage(Box(PaperDeep, 18))
							[
								RoundButton(SNew(STextBlock).Text(LOCTEXT("Fold", "\u00D7")).Font(Font("Bold", 18)).ColorAndOpacity(Ink), [this] { Explorer->Visit.Reading = INDEX_NONE; })
							]
						]
					]
				]
			]
		]
	];
}

TSharedRef<SWidget> SHbwOverlay::Position(const FHbwPosition& Position, bool bOther) const
{
	const FSure Sure = HowSure(Position.Confidence);
	const TSharedRef<SVerticalBox> Lines = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[Words(FText::FromString(Position.Claim), bOther ? "Regular" : "Bold", 13, Ink)]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 6, 0, 2)
		[
			SNew(SBorder).BorderImage(Box(Sure.Colour, 8)).Padding(FMargin(9, 3))[SNew(STextBlock).Text(Sure.Words).Font(Font("Bold", 10)).ColorAndOpacity(Paper)]
		];
	for (const FString& Source : Position.Sources)
	{
		Lines->AddSlot().AutoHeight().Padding(0, 3, 0, 0)[Words(FText::FromString(Source), "Regular", 11, InkSoft)];
	}
	return Lines;
}

/** Stop, play again and leave. The first two fold the page when there is something to see. */
TSharedRef<SWidget> SHbwOverlay::SceneButtons()
{
	const auto Stopped = [this] { return !Explorer.IsValid() || Explorer->Visit.bPlaying ? LOCTEXT("Stop", "Stop") : LOCTEXT("GoOn", "Go on"); };
	const auto Running = [this]  // at the end there is nothing to stop, and "Play again" is next to it
	{
		const FHbwMoment* Now = Explorer.IsValid() ? Explorer->Playing() : nullptr;
		return Now && Explorer->Visit.Clock < Now->LongS() ? EVisibility::Visible : EVisibility::Collapsed;
	};
	const TSharedRef<SWrapBox> Row = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(8, 8));
	const TSharedRef<SWidget> Toggle = Button(TAttribute<FText>::CreateLambda(Stopped), [this]
	{
		Explorer->TogglePlay();
		Explorer->Visit.Reading = Explorer->Visit.bPlaying ? INDEX_NONE : Explorer->Visit.Reading;
	});
	Toggle->SetVisibility(TAttribute<EVisibility>::CreateLambda(Running));
	Row->AddSlot()[Toggle];
	Row->AddSlot()[Button(LOCTEXT("Again", "Play again"), [this] { Explorer->PlayAgain(); })];
	Row->AddSlot()[Button(LOCTEXT("Leave", "Leave the scene"), [this] { Explorer->LeaveMoment(); })];
	return Row;
}

/** The scenes that play at a place. */
void SHbwOverlay::AddMoments(const FString& PlaceId)
{
	const TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
	for (int32 K = 0; K < Explorer->Moments.Num(); ++K)
	{
		if (Explorer->Moments[K].AtPlace == PlaceId)
		{
			List->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 8, 0, 0)[MomentButton(K)];
		}
	}
	if (List->NumSlots() == 0)
	{
		return;
	}
	PageAbout->AddSlot().AutoHeight().Padding(0, 26, 0, 0)[Words(LOCTEXT("BeThere", "Be there when it happens"), "Bold", 17, Clay)];
	PageAbout->AddSlot().AutoHeight()[List];
}

void SHbwOverlay::FillPage()
{
	Shown = Explorer->Visit.Reading;
	PageAbout->ClearChildren();
	PageClaims->ClearChildren();
	PageScroll->ScrollToStart();
	Settled = 0;
	if (Shown == INDEX_NONE)
	{
		return;
	}
	const FHbwPlace& Place = Explorer->PageAt(Shown);
	const FHbwMoment* Moment = Shown < Explorer->Places.Num() ? nullptr : &Explorer->Moments[Shown - Explorer->Places.Num()];
	const auto About = [this](float Above, const TSharedRef<SWidget>& Widget) { PageAbout->AddSlot().AutoHeight().Padding(0, Above, 0, 0)[Widget]; };
	const auto Known = [this](float Above, const TSharedRef<SWidget>& Widget) { PageClaims->AddSlot().AutoHeight().Padding(0, Above, 0, 0)[Widget]; };
	About(0, Words(FText::FromString(Place.Name), "Bold", 28, Ink));
	// Hebrew runs from the right, but the name still belongs under the title.
	About(4, SNew(SBox).HAlign(HAlign_Left)[SNew(STextBlock).Text(FText::FromString(Place.Original)).Font(OriginalFont(26)).ColorAndOpacity(Clay)]);
	About(12, Words(FText::FromString(Place.Summary), "Regular", 14, Ink));
	if (Moment)
	{
		About(14, SceneButtons());
	}
	else
	{
		const int32 Index = Shown;
		About(14, SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth()[Button(LOCTEXT("GoThere", "Go there"), [this, Index] { Explorer->GoTo(Index); })]);
		AddMoments(Place.Id);
	}
	if (Place.Events.Num() > 0)
	{
		About(26, Words(Moment ? LOCTEXT("Seen", "What you see") : LOCTEXT("Events", "What happened here"), "Bold", 17, Clay));
		for (const FHbwEvent& Event : Place.Events)
		{
			About(8, Words(FText::Format(LOCTEXT("Event", "{0} ({1})"), FText::FromString(Event.Name), FText::FromString(Event.Passages)), "Regular", 13, Ink));
		}
	}
	About(26, Words(LOCTEXT("Staging", "What we made up"), "Bold", 17, Clay));
	if (Moment)
	{
		for (const FHbwChoice& Choice : Moment->MadeUp)
		{
			About(10, Words(FText::FromString(Choice.Choice), "Bold", 12, Ink));
			About(2, Words(FText::FromString(Choice.Reason), "Regular", 11, InkSoft));
		}
		About(10, Words(LOCTEXT("StagingSceneFaces", "The faces"), "Bold", 12, Ink));
		// Only the realistic faces move, and only in the temple does the text let somebody speak: see feelings() in face_life.py.
		const FText Faces = Explorer->IsStorybook() ? LOCTEXT("StagingSceneFacesStory", "Nobody knows what these people looked like. Their looks are ours.")
			: Moment->Level == TEXT("Presentation") ? LOCTEXT("StagingSceneFacesSpeak", "Nobody knows what these people looked like. Their looks, smiles and moving lips are ours.")
			: LOCTEXT("StagingSceneFacesReal", "Nobody knows what these people looked like. Their looks and smiles are ours.");
		About(2, Words(Faces, "Regular", 11, InkSoft));
		About(10, Words(LOCTEXT("StagingSceneSound", "The sounds"), "Bold", 12, Ink));
		About(2, Words(LOCTEXT("StagingSceneSoundWhy", "Every sound in the scene is ours too. Nobody knows how it sounded."), "Regular", 11, InkSoft));
	}
	else
	{
		About(8, Words(LOCTEXT("StagingWords", "The shape of the land is measured. The houses, walls, trees and fields are ours, and so is the line of the road between two places. Nobody knows how they looked."), "Regular", 13, Ink));
		About(8, Words(LOCTEXT("StagingPeople", "The people are ours too, and so is every sound. What they say is only noise, because nobody wrote down such talk."), "Regular", 13, Ink));
		if (Place.Id == TEXT("place.jerusalem"))
		{
			About(8, Words(LOCTEXT("StagingCity", "The city wall is a plain stand-in. We have no cited line for it yet."), "Regular", 13, Ink));
		}
		if (Place.Id == TEXT("place.jerusalem-temple"))
		{
			About(8, Words(LOCTEXT("StagingTemple", "The sizes of the temple come from the sources on this page. Where they disagree, we built the first view and list the others."), "Regular", 13, Ink));
			About(8, Words(LOCTEXT("StagingTempleOurs", "Ours are the spot of the courts on the platform, the thickness of the walls, the carving, the colours of the stone, the stairs outside and the pattern of the curtain."), "Regular", 13, Ink));
			About(8, Words(LOCTEXT("StagingTempleTime", "Herod's builders were still at work when Jesus was born. We show it finished, in the morning. The fortress Antonia is not built yet."), "Regular", 13, Ink));
		}
	}

	Known(8, Words(LOCTEXT("Claims", "What we know, and how sure we are"), "Bold", 17, Clay));
	for (const FHbwClaim& Claim : Place.Claims)
	{
		Known(14, Position(Claim, false));
		for (const FHbwPosition& Other : Claim.Others)
		{
			Known(10, SNew(SBorder).BorderImage(Box(PaperDeep.CopyWithNewOpacity(0.6f), 10)).Padding(12)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Words(LOCTEXT("Other", "Another view"), "Bold", 11, Clay)]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 0)[Position(Other, true)]
			]);
		}
	}
}

#undef LOCTEXT_NAMESPACE
