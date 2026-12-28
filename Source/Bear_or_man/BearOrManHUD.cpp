// Copyright Epic Games, Inc. All Rights Reserved.

#include "BearOrManHUD.h"

#include "BearOrManCharacter.h"
#include "EnemyCharacter.h"
#include "HostileMan.h"
#include "Cigarette.h"
#include "Flashlight.h"
#include "RavenPhone.h"
#include "InventoryComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

void ABearOrManHUD::NotifyShotFeedback(bool bConfirmedHit)
{
    if (const UWorld* World = GetWorld())
    {
        LastShotTime = World->GetTimeSeconds();
        if (bConfirmedHit)
        {
            LastHitTime = LastShotTime;
        }
    }
}

void ABearOrManHUD::DrawHUD()
{
	Super::DrawHUD();

	if (!Canvas)
	{
		return;
	}

	const float CenterX = Canvas->ClipX * 0.5f;
	const float CenterY = Canvas->ClipY * 0.5f;

	UFont* SmallFont = GEngine ? GEngine->GetSmallFont() : nullptr;
	UFont* LargeFont = GEngine ? GEngine->GetLargeFont() : nullptr;

	// --- Прицел (четыре чёрточки с зазором в центре) ---
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
    const float ShotFade = 1.0f - FMath::Clamp((Now - LastShotTime) / 0.145f, 0.0f, 1.0f);
    const float HitFade = 1.0f - FMath::Clamp((Now - LastHitTime) / 0.19f, 0.0f, 1.0f);
    const float Gap = 4.0f + 4.0f * ShotFade * ShotFade;
	const float Length = 7.0f;
	const FLinearColor CrossColor(1.0f, 1.0f, 1.0f, 0.75f);

	DrawLine(CenterX - Gap - Length, CenterY, CenterX - Gap, CenterY, CrossColor, 1.5f);
	DrawLine(CenterX + Gap, CenterY, CenterX + Gap + Length, CenterY, CrossColor, 1.5f);
	DrawLine(CenterX, CenterY - Gap - Length, CenterX, CenterY - Gap, CrossColor, 1.5f);
	DrawLine(CenterX, CenterY + Gap, CenterX, CenterY + Gap + Length, CrossColor, 1.5f);

    if (HitFade > 0.0f)
    {
        const FLinearColor HitColor(1.0f, 0.88f, 0.66f, HitFade * HitFade);
        const float Edge = 12.0f + 2.0f * (1.0f - HitFade);
        for (int32 X : {-1, 1})
        {
            for (int32 Y : {-1, 1})
            {
                DrawLine(CenterX + 6.0f * X, CenterY + 6.0f * Y,
                    CenterX + Edge * X, CenterY + Edge * Y, HitColor, 1.7f);
            }
        }
    }

	ABearOrManCharacter* Character = Cast<ABearOrManCharacter>(GetOwningPawn());
	if (!Character)
	{
		return;
	}

	UInventoryComponent* Inventory = Character->GetInventory();
    if (Character->IsEscapeLoopActive())
    {
        const FLinearColor JournalColor(.83f,.80f,.73f,.92f);
        DrawText(TEXT("Tab - \u0436\u0443\u0440\u043d\u0430\u043b"),JournalColor,82.f,20.f,SmallFont,1.05f);
        TArray<FString> Lines;Character->GetEscapeJournalLines(Lines);
        if (!Lines.IsEmpty())
        {
            DrawRect(FLinearColor(0,0,0,.60f),72.f,43.f,FMath::Clamp(CenterX-82.f,120.f,660.f),24.f+Lines.Num()*23.f);
            for (int32 I=0;I<Lines.Num();++I)
            { DrawText(Lines[I],JournalColor,82.f,54.f+I*23.f,SmallFont,1.1f); }
        }
        if (Character->HasEscapeWinMessage())
        {
            const FString Win=TEXT("\u0421\u0432\u044f\u0437\u044c \u0443\u0441\u0442\u0430\u043d\u043e\u0432\u043b\u0435\u043d\u0430. \u0421\u0438\u0433\u043d\u0430\u043b \u043f\u0440\u0438\u043d\u044f\u0442.");
            float W=0,H=0;GetTextSize(Win,W,H,LargeFont,1.1f);
            DrawText(Win,JournalColor,CenterX-W*.5f,CenterY*.35f,LargeFont,1.1f);
        }
    }

	// --- Инвентарь: 10 ячеек снизу экрана ---
	if (Inventory)
	{
		const TArray<FInventorySlot>& Slots = Inventory->GetSlots();
		const int32 SlotCount = Slots.Num();

		if (SlotCount > 0)
		{
			const float SlotSize = FMath::Clamp(Canvas->ClipX * 0.042f, 40.0f, 66.0f);
			const float SlotGap = FMath::Max(4.0f, SlotSize * 0.09f);
			const float TotalWidth = SlotCount * SlotSize + (SlotCount - 1) * SlotGap;
			const float StartX = CenterX - TotalWidth * 0.5f;
			const float SlotY = Canvas->ClipY - SlotSize - 24.0f;

			for (int32 Index = 0; Index < SlotCount; ++Index)
			{
				const float SlotX = StartX + Index * (SlotSize + SlotGap);
				const bool bSelected = (Index == Inventory->GetSelectedSlot());

				const FLinearColor Background = bSelected
					? FLinearColor(0.18f, 0.15f, 0.03f, 0.75f)
					: FLinearColor(0.0f, 0.0f, 0.0f, 0.45f);
				DrawRect(Background, SlotX, SlotY, SlotSize, SlotSize);

				const FLinearColor BorderColor = bSelected
					? FLinearColor(1.0f, 0.82f, 0.2f, 1.0f)
					: FLinearColor(1.0f, 1.0f, 1.0f, 0.25f);
				const float BorderThickness = bSelected ? 2.0f : 1.0f;

				DrawLine(SlotX, SlotY, SlotX + SlotSize, SlotY, BorderColor, BorderThickness);
				DrawLine(SlotX, SlotY + SlotSize, SlotX + SlotSize, SlotY + SlotSize, BorderColor, BorderThickness);
				DrawLine(SlotX, SlotY, SlotX, SlotY + SlotSize, BorderColor, BorderThickness);
				DrawLine(SlotX + SlotSize, SlotY, SlotX + SlotSize, SlotY + SlotSize, BorderColor, BorderThickness);

				// Номер ячейки: 1..9, затем 0
				const FString SlotNumber = FString::FromInt((Index + 1) % 10);
				DrawText(SlotNumber, FLinearColor(1.0f, 1.0f, 1.0f, 0.6f), SlotX + 4.0f, SlotY + 2.0f, SmallFont, 0.85f);

				// Короткое имя предмета/оружия
				if (Slots[Index].Item)
				{
					const AInventoryItem* SlotItem = Slots[Index].Item;

					// Цветная плашка снизу — быстрый способ отличить оружие от предметов
					DrawRect(SlotItem->GetIconColor() * 0.55f, SlotX + 3.0f, SlotY + SlotSize - 7.0f, SlotSize - 6.0f, 4.0f);

					const FString ItemName = SlotItem->GetShortName();
					float NameWidth = 0.0f;
					float NameHeight = 0.0f;
					GetTextSize(ItemName, NameWidth, NameHeight, SmallFont, 1.0f);

					DrawText(ItemName, FLinearColor::White,
						SlotX + (SlotSize - NameWidth) * 0.5f,
						SlotY + (SlotSize - NameHeight) * 0.5f - 3.0f,
						SmallFont, 1.0f);

					// Количество в стопке
					if (Slots[Index].Count > 1)
					{
						const FString CountText = FString::Printf(TEXT("x%d"), Slots[Index].Count);
						float CountWidth = 0.0f;
						float CountHeight = 0.0f;
						GetTextSize(CountText, CountWidth, CountHeight, SmallFont, 0.9f);

						DrawText(CountText, FLinearColor(1.0f, 0.92f, 0.55f, 1.0f),
							SlotX + SlotSize - CountWidth - 4.0f,
							SlotY + 2.0f,
							SmallFont, 0.9f);
					}
				}
			}
		}
	}

	// --- Шкала здоровья слева ---
	{
		const float BarWidth = 16.0f;
		const float BarHeight = FMath::Clamp(Canvas->ClipY * 0.30f, 150.0f, 300.0f);
		const float BarX = 44.0f;
		const float BarY = CenterY - BarHeight * 0.5f;
		const float Alpha = Character->GetHealthPercent();
		const float InnerHeight = (BarHeight - 4.0f) * Alpha;

		DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.55f), BarX, BarY, BarWidth, BarHeight);

		const FLinearColor FillColor = FLinearColor::LerpUsingHSV(
			FLinearColor(0.80f, 0.10f, 0.10f), FLinearColor(0.15f, 0.80f, 0.25f), Alpha);

		DrawRect(FillColor, BarX + 2.0f, BarY + 2.0f + (BarHeight - 4.0f - InnerHeight), BarWidth - 4.0f, InnerHeight);

		const FLinearColor BorderColor(1.0f, 1.0f, 1.0f, 0.28f);
		DrawRect(BorderColor, BarX, BarY, BarWidth, 1.0f);
		DrawRect(BorderColor, BarX, BarY + BarHeight - 1.0f, BarWidth, 1.0f);
		DrawRect(BorderColor, BarX, BarY, 1.0f, BarHeight);
		DrawRect(BorderColor, BarX + BarWidth - 1.0f, BarY, 1.0f, BarHeight);

		DrawText(TEXT("ХП"), FLinearColor::White, BarX + 1.0f, BarY - 20.0f, SmallFont, 1.0f);

		const FString HealthText = FString::Printf(TEXT("%d"), FMath::CeilToInt(Character->GetHealth()));
		DrawText(HealthText, FLinearColor::White, BarX - 1.0f, BarY + BarHeight + 6.0f, SmallFont, 1.0f);
	}

	// --- Шкала страха справа ---
	{
		const float BarWidth = 16.0f;
		const float BarHeight = FMath::Clamp(Canvas->ClipY * 0.30f, 150.0f, 300.0f);
		const float BarX = Canvas->ClipX - 44.0f - BarWidth;
		const float BarY = CenterY - BarHeight * 0.5f;
		const float Alpha = Character->GetFearPercent();
		const float InnerHeight = (BarHeight - 4.0f) * Alpha;

		DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.55f), BarX, BarY, BarWidth, BarHeight);

		const FLinearColor FillColor = FLinearColor::LerpUsingHSV(
			FLinearColor(0.25f, 0.55f, 0.90f), FLinearColor(0.85f, 0.15f, 0.35f), Alpha);

		DrawRect(FillColor, BarX + 2.0f, BarY + 2.0f + (BarHeight - 4.0f - InnerHeight), BarWidth - 4.0f, InnerHeight);

		const FLinearColor BorderColor(1.0f, 1.0f, 1.0f, 0.28f);
		DrawRect(BorderColor, BarX, BarY, BarWidth, 1.0f);
		DrawRect(BorderColor, BarX, BarY + BarHeight - 1.0f, BarWidth, 1.0f);
		DrawRect(BorderColor, BarX, BarY, 1.0f, BarHeight);
		DrawRect(BorderColor, BarX + BarWidth - 1.0f, BarY, 1.0f, BarHeight);

		DrawText(TEXT("СТРАХ"), FLinearColor::White, BarX - 8.0f, BarY - 20.0f, SmallFont, 1.0f);

		const FString FearText = FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Character->GetFearPercent() * 100.0f));
		DrawText(FearText, FLinearColor::White, BarX - 3.0f, BarY + BarHeight + 6.0f, SmallFont, 1.0f);
	}

	// --- Полоски здоровья врагов (над головой) ---
	// Только лёгкий реестр врагов вместо TActorIterator по всему миру каждый кадр.
	// У людей (HostileMan) и пассивного медведя полос HP нет — обычно список пуст.
	APlayerController* OwningPC = GetOwningPlayerController();
	if (OwningPC)
	{
		const FVector PlayerLocation = Character->GetActorLocation();
		const float MaxDistanceSq = FMath::Square(4500.0f);
		for (const TWeakObjectPtr<AEnemyCharacter>& WeakEnemy : AEnemyCharacter::GetAllEnemies())
		{
			AEnemyCharacter* Enemy = WeakEnemy.Get();
			if (!IsValid(Enemy) || Enemy->IsA<AHostileMan>() || Enemy->IsPassiveBear() || Enemy->GetHealthPercent()<=0.f)
			{
				continue;
			}

			const FVector EnemyLocation = Enemy->GetActorLocation();
			if (FVector::DistSquared(EnemyLocation, PlayerLocation) > MaxDistanceSq)
			{
				continue;
			}

			FVector2D ScreenPos;
			if (!UGameplayStatics::ProjectWorldToScreen(OwningPC, Enemy->GetHealthBarWorldLocation(), ScreenPos, true))
			{
				continue;
			}

			const float BarWidth = 64.0f;
			const float BarHeight = 6.0f;
			const float BarX = ScreenPos.X - BarWidth * 0.5f;
			const float BarY = ScreenPos.Y;
			const float Ratio = Enemy->GetHealthPercent();

			DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.6f), BarX - 1.0f, BarY - 1.0f, BarWidth + 2.0f, BarHeight + 2.0f);
			DrawRect(FLinearColor(0.60f, 0.10f, 0.08f, 0.9f), BarX, BarY, BarWidth, BarHeight);
			DrawRect(FLinearColor(0.20f, 0.85f, 0.25f, 0.9f), BarX, BarY, BarWidth * Ratio, BarHeight);
		}
	}

	// --- Патроны и состояние оружия ---
	if (Inventory)
	{
		if (AFirearm* Weapon = Inventory->GetCurrentFirearm())
		{
			const FString AmmoText = FString::Printf(TEXT("%d / %d"),
				Weapon->GetAmmoInMagazine(), Weapon->GetReserveAmmo());

			float AmmoWidth = 0.0f;
			float AmmoHeight = 0.0f;
			GetTextSize(AmmoText, AmmoWidth, AmmoHeight, LargeFont, 1.4f);

			const float AmmoX = Canvas->ClipX - AmmoWidth - 40.0f;
			const float AmmoY = Canvas->ClipY - AmmoHeight - 40.0f;
			DrawText(AmmoText, FLinearColor::White, AmmoX, AmmoY, LargeFont, 1.4f);

			const FString WeaponName = Weapon->GetDisplayName();
			float WeaponNameWidth = 0.0f;
			float WeaponNameHeight = 0.0f;
			GetTextSize(WeaponName, WeaponNameWidth, WeaponNameHeight, SmallFont, 1.0f);
			DrawText(WeaponName, FLinearColor(1.0f, 1.0f, 1.0f, 0.75f),
				Canvas->ClipX - WeaponNameWidth - 40.0f, AmmoY - WeaponNameHeight - 4.0f,
				SmallFont, 1.0f);

			if (Weapon->IsReloading())
			{
				const FString ReloadText = TEXT("ПЕРЕЗАРЯДКА...");
				float ReloadWidth = 0.0f;
				float ReloadHeight = 0.0f;
				GetTextSize(ReloadText, ReloadWidth, ReloadHeight, SmallFont, 1.2f);
				DrawText(ReloadText, FLinearColor(1.0f, 0.8f, 0.2f, 1.0f),
					CenterX - ReloadWidth * 0.5f, CenterY + 70.0f, SmallFont, 1.2f);
                constexpr float ReloadBarWidth = 92.0f;
                const float BarX = CenterX - ReloadBarWidth * 0.5f;
                const float BarY = CenterY + 74.0f + ReloadHeight;
                DrawRect(FLinearColor(0.06f, 0.04f, 0.03f, 0.8f), BarX, BarY, ReloadBarWidth, 3.0f);
                DrawRect(FLinearColor(0.98f, 0.72f, 0.36f, 0.9f), BarX, BarY,
                    ReloadBarWidth * Weapon->GetReloadProgress(), 3.0f);
			}
			else if (Weapon->GetAmmoInMagazine() <= 0)
			{
				const bool bHasReserve = Weapon->GetReserveAmmo() > 0;
				const FString EmptyText = bHasReserve ? TEXT("R — перезарядить") : TEXT("ПАТРОНЫ КОНЧИЛИСЬ");
				const FLinearColor EmptyColor = bHasReserve
					? FLinearColor(1.0f, 0.85f, 0.25f, 1.0f)
					: FLinearColor(1.0f, 0.3f, 0.3f, 1.0f);

				float EmptyWidth = 0.0f;
				float EmptyHeight = 0.0f;
				GetTextSize(EmptyText, EmptyWidth, EmptyHeight, SmallFont, 1.2f);
				DrawText(EmptyText, EmptyColor, CenterX - EmptyWidth * 0.5f, CenterY + 70.0f, SmallFont, 1.2f);
			}
		}
	}

	// --- Предмет (не оружие) в руках: название ---
	if (Inventory)
	{
		if (AInventoryItem* CurrentItem = Inventory->GetCurrentItem())
		{
			if (!CurrentItem->IsFirearm())
			{
				FString ItemName = CurrentItem->GetDisplayName();

				if (const AFlashlight* Flashlight = Cast<AFlashlight>(CurrentItem))
				{
					ItemName += Flashlight->IsOn() ? TEXT("   ВКЛ") : TEXT("   ВЫКЛ");
				}
				else if (const ARavenPhone* Phone = Cast<ARavenPhone>(CurrentItem))
				{
					ItemName += Phone->IsOpen() ? TEXT("   ЭКРАН ОТКРЫТ") : TEXT("   ЭКРАН ЗАКРЫТ");
				}

				const int32 ItemCount = Inventory->GetSelectedSlotCount();
				if (ItemCount > 1)
				{
					ItemName += FString::Printf(TEXT("   x%d"), ItemCount);
				}

				float NameWidth = 0.0f;
				float NameHeight = 0.0f;
				GetTextSize(ItemName, NameWidth, NameHeight, LargeFont, 1.2f);
				DrawText(ItemName, FLinearColor::White,
					Canvas->ClipX - NameWidth - 40.0f, Canvas->ClipY - NameHeight - 40.0f,
					LargeFont, 1.2f);
			}
		}
	}

	// --- Подсказки по взаимодействию ---
	FString Hint;
	const bool bItemInReach = Character->FindHoldableInReach() != nullptr;

	const AFlashlight* HeldFlashlight = Inventory ? Cast<AFlashlight>(Inventory->GetCurrentItem()) : nullptr;
	const ACigarette* HeldCigarette = Inventory ? Cast<ACigarette>(Inventory->GetCurrentItem()) : nullptr;
	const ARavenPhone* HeldPhone = Inventory ? Cast<ARavenPhone>(Inventory->GetCurrentItem()) : nullptr;

	if (Character->IsHoldingObject())
	{
		if (HeldFlashlight)
		{
			Hint = bItemInReach
				? TEXT("F — вкл/выкл    E — подобрать    Q — выбросить")
				: TEXT("F — вкл/выкл    Q — выбросить");
		}
		else if (HeldCigarette)
		{
			Hint = bItemInReach
				? TEXT("ЛКМ — затянуться    E — подобрать    Q — выбросить")
				: TEXT("ЛКМ — затянуться    Q — выбросить");
		}
		else if (HeldPhone)
		{
			Hint = bItemInReach
				? (HeldPhone->IsOpen()
					? TEXT("ПКМ — убрать    E — подобрать    Q — выбросить")
					: TEXT("ПКМ — открыть    E — подобрать    Q — выбросить"))
				: (HeldPhone->IsOpen()
					? TEXT("ПКМ — убрать    Q — выбросить")
					: TEXT("ПКМ — открыть    Q — выбросить"));
		}
		else
		{
			Hint = bItemInReach ? TEXT("E — подобрать    Q — выбросить") : TEXT("Q — выбросить");
		}
	}
	else if (bItemInReach)
	{
		Hint = (Inventory && !Inventory->HasFreeSlot())
			? TEXT("Инвентарь полон")
			: TEXT("E — подобрать в инвентарь");
	}

	if (!Hint.IsEmpty())
	{
		float TextWidth = 0.0f;
		float TextHeight = 0.0f;
		GetTextSize(Hint, TextWidth, TextHeight, SmallFont, 1.2f);

        if (Character->IsEscapeLoopActive() && !bItemInReach && !Character->GetEscapePrompt().IsEmpty())
        {
            DrawRect(FLinearColor(0,0,0,.78f),CenterX-TextWidth*.5f-9.f,CenterY+36.f,TextWidth+18.f,TextHeight+8.f);
        }
		DrawText(Hint, FLinearColor::White, CenterX - TextWidth * 0.5f, CenterY + 40.0f, SmallFont, 1.2f);
	}
    if (Character->IsEscapeLoopActive() && !bItemInReach)
    {
        const FString Prompt=Character->GetEscapePrompt();
        if (!Prompt.IsEmpty())
        {
            float W=0,H=0;GetTextSize(Prompt,W,H,SmallFont,1.1f);
            DrawRect(FLinearColor(0,0,0,.86f),CenterX-W*.5f-10.f,CenterY+64.f,W+20.f,H+8.f);
            DrawText(Prompt,FLinearColor(.93f,.90f,.83f,1.f),CenterX-W*.5f,CenterY+68.f,SmallFont,1.1f);
        }
    }
}
