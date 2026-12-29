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
	constexpr float BarFill = 0.5f;  // how much of the land the paper hides; the panel hides more, because people read in it
	constexpr float PanelFill = 0.8f;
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

	/** Without the shadows at its ends, which look like a scroll bar lying across the panel. */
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
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill).Padding(EdgeGap, EdgeGap + BarHigh + 12, EdgeGap, EdgeGap)[Panel()]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(EdgeGap)[Bar()]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(EdgeGap)
		[
			SNew(SBox).Visibility(EVisibility::HitTestInvisible)
			[
				Sheet(BarFill, 14, FMargin(16, 8), SNew(STextBlock).Font(Font("Regular", 12)).ColorAndOpacity(Ink).Text_Lambda([this]
				{
					switch (Explorer.IsValid() ? Explorer->Visit.Mode : EHbwMode::Walk)
					{
					case EHbwMode::Fly:
						return LOCTEXT("HelpFly", "Drag to look  ·  W A S D to fly  ·  E up, Q down  ·  Shift faster  ·  F to land  ·  Click a name to read about it");
					case EHbwMode::Road:
						return LOCTEXT("HelpRoad", "Following the road  ·  Mouse wheel for speed  ·  Drag to look around  ·  W to leave the road  ·  F to land");
					default:
						return LOCTEXT("HelpWalk", "Drag to look  ·  W A S D or arrows to walk  ·  Shift to run  ·  F to fly  ·  Click a name to read about it");
					}
				}))
			]
		]
	];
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

/** One row in the middle of the top edge, and under it the list of places while it is open. */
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
			SNew(STextBlock).Text(this, &SHbwOverlay::Where).Font(Font("Bold", 15)).ColorAndOpacity(Ink).OverflowPolicy(ETextOverflowPolicy::Ellipsis).Justification(ETextJustify::Center)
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
		Button(LOCTEXT("Go", "Go to a place"), [this] { bGoListOpen = !bGoListOpen; }, TAttribute<bool>::CreateLambda([this] { return bGoListOpen; }), ButtonFill)
	];
	Add(TAttribute<FText>::CreateLambda([this] { return Explorer.IsValid() && Explorer->IsStorybook() ? LOCTEXT("ToReal", "Realistic look") : LOCTEXT("ToStory", "Storybook look"); }),
		[this] { Explorer->SwitchLook(); }, Never);
	Add(LOCTEXT("Quit", "Quit"), [] { FPlatformMisc::RequestExit(false); }, Never);
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			SNew(SBox).HeightOverride(BarHigh)[Sheet(BarFill, 16, FMargin(10, 0), Row)]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 12, 0, 0)
		[
			SNew(SBox).Visibility_Lambda([this] { return bGoListOpen ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed; })
			[
				Sheet(BarFill, 16, FMargin(12), GoList())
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
	return List;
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
		Spot.bShown = Away < FarM && Screen.X > 0 && UGameplayStatics::ProjectWorldToScreen(Player.Get(), FVector(Place.At.X, -Place.At.Y, Up) * 100, Point);
		if (!Spot.bShown)
		{
			continue;
		}
		if (Away > AlwaysM && !Explorer->Ground.IsClear(FVector(Explorer->Visit.At, Explorer->Visit.Up), FVector(Place.At, Up)))
		{
			Spot.bShown = false;  // it lies behind a hill
			continue;
		}
		Spot.At = Point / Screen * Geometry.GetLocalSize();
		Spot.At.Y = FMath::Max(Spot.At.Y, EdgeGap + BarHigh + 48.0);  // under the bar, not behind it
		// Of two names in the same spot, the nearer place keeps its name.
		const float Half = 22 + 5.0f * Place.Name.Len();
		const FSlateRect Room(Spot.At.X - Half, Spot.At.Y - 40, Spot.At.X + Half, Spot.At.Y);
		Spot.bShown = !Taken.ContainsByPredicate([&Room](const FSlateRect& Other) { return FSlateRect::DoRectanglesIntersect(Room, Other); });
		if (Spot.bShown)
		{
			Taken.Add(Room);
		}
	}
	++Settled;
	if (Shown != Explorer->Visit.Reading)
	{
		Settled = 0;
		FillPanel();
	}
	PanelScroll->SetRenderOpacity(Settled > 2 ? 1.0f : 0.0f);
}

TSharedRef<SWidget> SHbwOverlay::Panel()
{
	return SNew(SBox).WidthOverride(560).Visibility_Lambda([this] { return Shown == INDEX_NONE ? EVisibility::Collapsed : EVisibility::SelfHitTestInvisible; })
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().FillHeight(1).VAlign(VAlign_Top)
		[
			Sheet(PanelFill, 16, FMargin(24, 20, 12, 20),
				SAssignNew(PanelScroll, SScrollBox).Style(&PlainScroll()).ScrollBarThickness(FVector2D(6, 6))
				+ SScrollBox::Slot().Padding(0, 0, 14, 0)[SAssignNew(PanelBody, SVerticalBox)])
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

void SHbwOverlay::FillPanel()
{
	Shown = Explorer->Visit.Reading;
	PanelBody->ClearChildren();
	PanelScroll->ScrollToStart();
	if (Shown == INDEX_NONE)
	{
		return;
	}
	const FHbwPlace& Place = Explorer->Places[Shown];
	const auto Add = [this](float Above, const TSharedRef<SWidget>& Widget) { PanelBody->AddSlot().AutoHeight().Padding(0, Above, 0, 0)[Widget]; };
	Add(0, SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1)[Words(FText::FromString(Place.Name), "Bold", 24, Ink)]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[Button(LOCTEXT("Close", "Close"), [this] { Explorer->Visit.Reading = INDEX_NONE; })]);
	// Hebrew runs from the right, but the name still belongs under the title.
	Add(4, SNew(SBox).HAlign(HAlign_Left)[SNew(STextBlock).Text(FText::FromString(Place.Original)).Font(OriginalFont(22)).ColorAndOpacity(Clay)]);
	Add(10, Words(FText::FromString(Place.Summary), "Regular", 13, Ink));
	const int32 Index = Shown;
	Add(12, SNew(SHorizontalBox) + SHorizontalBox::Slot().AutoWidth()[Button(LOCTEXT("GoThere", "Go there"), [this, Index] { Explorer->GoTo(Index); })]);
	if (Place.Events.Num() > 0)
	{
		Add(18, Words(LOCTEXT("Events", "What happened here"), "Bold", 16, Clay));
		for (const FHbwEvent& Event : Place.Events)
		{
			Add(6, Words(FText::Format(LOCTEXT("Event", "{0} ({1})"), FText::FromString(Event.Name), FText::FromString(Event.Passages)), "Regular", 13, Ink));
		}
	}
	Add(18, Words(LOCTEXT("Claims", "What we know, and how sure we are"), "Bold", 16, Clay));
	for (const FHbwClaim& Claim : Place.Claims)
	{
		Add(12, Position(Claim, false));
		for (const FHbwPosition& Other : Claim.Others)
		{
			Add(8, SNew(SBorder).BorderImage(Box(PaperDeep, 10)).Padding(12)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Words(LOCTEXT("Other", "Another view"), "Bold", 11, Clay)]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 0)[Position(Other, true)]
			]);
		}
	}
	Add(18, Words(LOCTEXT("Staging", "What we made up"), "Bold", 16, Clay));
	Add(6, Words(LOCTEXT("StagingWords", "The shape of the land is measured. The houses, walls, trees and fields are ours, and so is the line of the road between two places. Nobody knows how they looked."), "Regular", 13, Ink));
}

#undef LOCTEXT_NAMESPACE
