// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "RavenPhoneWidget.generated.h"

class UTextBlock;

/**
 * Экран телефона перед глазами игрока (UMG-виджет собирается из C++ без .uasset).
 * Пока домашний экран без приложений: корпус-безель, экран, статус-бар
 * (оператор/часы/заряд), большие часы с датой, заглушка «Приложений пока нет».
 * Приложения добавляются в Column (зона под строкой статуса).
 */
UCLASS()
class BEAR_OR_MAN_API URavenPhoneWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	virtual void NativeOnInitialized() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

protected:
	/** Цвет корпуса (безель) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Phone")
	FLinearColor BezelColor = FLinearColor(0.015f, 0.018f, 0.024f, 1.0f);

	/** Цвет экрана */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Phone")
	FLinearColor ScreenColor = FLinearColor(0.040f, 0.075f, 0.105f, 1.0f);

	/** Акцентный цвет (оператор, заголовки) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Phone")
	FLinearColor AccentColor = FLinearColor(0.42f, 0.80f, 0.92f, 1.0f);

	/** Имя «оператора» */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Phone")
	FString CarrierName = TEXT("RAVENNET");

	/** Заряд батареи (декоративный, пока нет приложений) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Phone")
	int32 BatteryPercent = 84;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> TimeText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> SignalText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> BatteryText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> BigClockText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> DateText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> EmptyText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> HintText;

private:
	void BuildUI();
	UTextBlock* MakeText(const TCHAR* Name, const FString& Text, int32 Size, const FSlateColor& Color);

	bool bBuilt = false;
	float NextClockRefresh = 0.0f;
	FString LastClock;
};
