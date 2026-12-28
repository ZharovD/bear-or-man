// Copyright Epic Games, Inc. All Rights Reserved.

#include "RavenPhoneWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Styling/CoreStyle.h"

namespace
{
	constexpr float PhoneWidth = 430.0f;
	constexpr float PhoneHeight = 820.0f;
	constexpr float PhoneBezel = 10.0f;
}

UTextBlock* URavenPhoneWidget::MakeText(const TCHAR* Name, const FString& Text, int32 Size, const FSlateColor& Color)
{
	UTextBlock* Label = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
	Label->SetText(FText::FromString(Text));
	Label->SetFont(FCoreStyle::GetDefaultFontStyle("Regular", Size));
	Label->SetColorAndOpacity(Color);
	return Label;
}

void URavenPhoneWidget::NativeOnInitialized()
{
	Super::NativeOnInitialized();
	// Дерево виджетов должно существовать до TakeWidget/RebuildWidget, иначе Slate соберёт пустой корень.
	BuildUI();
}

void URavenPhoneWidget::NativeConstruct()
{
	Super::NativeConstruct();
	BuildUI();
}

void URavenPhoneWidget::BuildUI()
{
	if (bBuilt || !WidgetTree)
	{
		return;
	}
	bBuilt = true;

	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("PhoneCanvas"));
	WidgetTree->RootWidget = Root;

	// Корпус телефона — фиксированный прямоугольник перед лицом игрока (чуть ниже центра).
	USizeBox* Shell = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PhoneShell"));
	Shell->SetWidthOverride(PhoneWidth);
	Shell->SetHeightOverride(PhoneHeight);
	UCanvasPanelSlot* ShellSlot = Root->AddChildToCanvas(Shell);
	ShellSlot->SetAnchors(FAnchors(0.5f, 0.5f));
	ShellSlot->SetAlignment(FVector2D(0.5f, 0.5f));
	ShellSlot->SetPosition(FVector2D(0.0f, 0.0f));
	ShellSlot->SetAutoSize(false);
	ShellSlot->SetSize(FVector2D(PhoneWidth, PhoneHeight));

	// Безель (тёмная рамка корпуса)
	UBorder* Bezel = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PhoneBezel"));
	Bezel->SetBrushColor(BezelColor);
	Bezel->SetPadding(FMargin(PhoneBezel));
	Shell->AddChild(Bezel);

	// Экран
	UBorder* Screen = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PhoneScreen"));
	Screen->SetBrushColor(ScreenColor);
	Screen->SetPadding(FMargin(22.0f, 14.0f, 22.0f, 14.0f));
	Bezel->SetContent(Screen);

	UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PhoneColumn"));
	Screen->SetContent(Column);

	// --- Статус-бар: оператор | часы | заряд ---
	UHorizontalBox* StatusBar = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("StatusBar"));
	Column->AddChildToVerticalBox(StatusBar);

	SignalText = MakeText(TEXT("SignalText"), CarrierName, 11, AccentColor);
	UHorizontalBoxSlot* SignalItem = StatusBar->AddChildToHorizontalBox(SignalText);
	SignalItem->SetVerticalAlignment(VAlign_Center);

	USpacer* StatusSpace1 = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("StatusSpace1"));
	UHorizontalBoxSlot* StatusSpace1Item = StatusBar->AddChildToHorizontalBox(StatusSpace1);
	StatusSpace1Item->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	TimeText = MakeText(TEXT("TimeText"), TEXT("--:--"), 11, FSlateColor(FLinearColor::White));
	UHorizontalBoxSlot* TimeItem = StatusBar->AddChildToHorizontalBox(TimeText);
	TimeItem->SetHorizontalAlignment(HAlign_Center);
	TimeItem->SetVerticalAlignment(VAlign_Center);

	USpacer* StatusSpace2 = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("StatusSpace2"));
	UHorizontalBoxSlot* StatusSpace2Item = StatusBar->AddChildToHorizontalBox(StatusSpace2);
	StatusSpace2Item->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	BatteryText = MakeText(TEXT("BatteryText"), FString::Printf(TEXT("%d%%"), BatteryPercent), 11, FSlateColor(FLinearColor::White));
	UHorizontalBoxSlot* BatteryItem = StatusBar->AddChildToHorizontalBox(BatteryText);
	BatteryItem->SetHorizontalAlignment(HAlign_Right);
	BatteryItem->SetVerticalAlignment(VAlign_Center);

	// --- Большие часы и дата ---
	// Вертикальный отступ фиксированной высоты (USpacer через USizeBox)
	auto AddSpacer = [this, Column](float Height)
	{
		USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
		Box->SetHeightOverride(Height);
		Box->AddChild(WidgetTree->ConstructWidget<USpacer>());
		Column->AddChildToVerticalBox(Box);
	};
	AddSpacer(70.0f);

	BigClockText = MakeText(TEXT("BigClockText"), TEXT("--:--"), 56, FSlateColor(FLinearColor(0.92f, 0.96f, 1.0f)));
	BigClockText->SetJustification(ETextJustify::Center);
	UVerticalBoxSlot* BigClockItem = Column->AddChildToVerticalBox(BigClockText);
	BigClockItem->SetHorizontalAlignment(HAlign_Fill);

	DateText = MakeText(TEXT("DateText"), TEXT(""), 13, FSlateColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.55f)));
	DateText->SetJustification(ETextJustify::Center);
	UVerticalBoxSlot* DateItem = Column->AddChildToVerticalBox(DateText);
	DateItem->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));

	// --- Тонкий разделитель ---
	AddSpacer(26.0f);

	USizeBox* DividerBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("DividerBox"));
	DividerBox->SetHeightOverride(1.0f);
	UBorder* Divider = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Divider"));
	Divider->SetBrushColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.10f));
	DividerBox->AddChild(Divider);
	Column->AddChildToVerticalBox(DividerBox);

	// --- Домашний экран: приложений пока нет ---
	USpacer* EmptyTopSpace = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("EmptyTopSpace"));
	UVerticalBoxSlot* EmptyTopItem = Column->AddChildToVerticalBox(EmptyTopSpace);
	EmptyTopItem->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	EmptyText = MakeText(TEXT("EmptyText"), TEXT("Приложений пока нет.\nЗдесь появятся приложения."), 14,
		FSlateColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.60f)));
	EmptyText->SetJustification(ETextJustify::Center);
	UVerticalBoxSlot* EmptyItem = Column->AddChildToVerticalBox(EmptyText);
	EmptyItem->SetHorizontalAlignment(HAlign_Fill);

	USpacer* BottomFill = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("BottomFill"));
	UVerticalBoxSlot* BottomFillItem = Column->AddChildToVerticalBox(BottomFill);
	BottomFillItem->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	// --- Нижняя подсказка и полоска «жеста» ---
	HintText = MakeText(TEXT("HintText"), TEXT("ПКМ — убрать телефон"), 12, FSlateColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.45f)));
	HintText->SetJustification(ETextJustify::Center);
	Column->AddChildToVerticalBox(HintText);

	AddSpacer(10.0f);

	UHorizontalBox* HomeBarRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HomeBarRow"));
	Column->AddChildToVerticalBox(HomeBarRow);
	USpacer* HomeLeft = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("HomeLeft"));
	HomeBarRow->AddChildToHorizontalBox(HomeLeft)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	USizeBox* HomeBarBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HomeBarBox"));
	HomeBarBox->SetWidthOverride(120.0f);
	HomeBarBox->SetHeightOverride(4.0f);
	UBorder* HomeBar = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HomeBar"));
	HomeBar->SetBrushColor(FLinearColor(1.0f, 1.0f, 1.0f, 0.35f));
	HomeBarBox->AddChild(HomeBar);
	HomeBarRow->AddChildToHorizontalBox(HomeBarBox);
	USpacer* HomeRight = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("HomeRight"));
	HomeBarRow->AddChildToHorizontalBox(HomeRight)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
}

void URavenPhoneWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!TimeText)
	{
		return;
	}
	// Часы обновляем раз в секунду, а не каждый кадр.
	NextClockRefresh -= InDeltaTime;
	if (NextClockRefresh > 0.0f)
	{
		return;
	}
	NextClockRefresh = 1.0f;

	const FDateTime Now = FDateTime::Now();
	const FString Clock = Now.ToString(TEXT("%H:%M"));
	if (Clock != LastClock)
	{
		LastClock = Clock;
		TimeText->SetText(FText::FromString(Clock));
		if (BigClockText)
		{
			BigClockText->SetText(FText::FromString(Clock));
		}
		static const TCHAR* Months[] = { TEXT("января"), TEXT("февраля"), TEXT("марта"), TEXT("апреля"), TEXT("мая"), TEXT("июня"),
			TEXT("июля"), TEXT("августа"), TEXT("сентября"), TEXT("октября"), TEXT("ноября"), TEXT("декабря") };
		if (DateText)
		{
			const int32 Month = FMath::Clamp(Now.GetMonth() - 1, 0, 11);
			DateText->SetText(FText::FromString(FString::Printf(TEXT("%d %s"), Now.GetDay(), Months[Month])));
		}
	}
}
