#pragma once

#include "CoreMinimal.h"
#include "EnemyCharacter.h"
#include "HostileMan.generated.h"

class UAnimSequence;
class USkeletalMesh;

UCLASS()
class BEAR_OR_MAN_API AHostileMan : public AEnemyCharacter
{
    GENERATED_BODY()

public:
    AHostileMan();
    void ConfigureVariant(int32 InVariant);
    static float VariantHalfHeight(int32 InVariant);
    bool IsDead() const { return bDead; }
    bool IsWatchingPlayer() const { return bWatchingPlayer && State==EEnemyState::Wander; }
    int32 GetVariant() const { return Variant; }
    virtual void Tick(float DeltaSeconds) override;

protected:
    virtual void BeginPlay() override;
    virtual bool CanDetectPlayer(const ABearOrManCharacter* Player) const override;
    virtual bool HoldBeforeChase(ABearOrManCharacter* Player,float Distance,float DeltaSeconds) override;
    virtual void TryAttack(ABearOrManCharacter* Player) override;
    virtual void HandleDeath() override;

private:
    void SetClip(UAnimSequence* Animation, bool bLoop);
    bool HasClearSight(const ABearOrManCharacter* Player) const;
    void EndHumanWatch(double Now,const TCHAR* Reason);
    bool HasPlayerViewLine(const ABearOrManCharacter* Player) const;
    bool bWatchingPlayer=false;
    uint32 WatchRejectMask=0; // diagnostic reasons logged once per actor, opt-in only
    double WatchStartsAt=0.0, WatchEndsAt=0.0, NextWatchProbeAt=0.0;
    // Кэш дорогого sight-trace обнаружения: шаг ~0.1 с, у каждого NPC своя фаза
    mutable double NextDetectSightAt=0.0;
    mutable bool bCachedDetectSight=false;
    float DetectProbePhase=0.0f;
    float LastPlayRate=-1.0f;
    FVector WatchOrigin=FVector::ZeroVector;
    int32 Variant = 0;
    float SwingHitTime = 0.0f;
    float AttackVisualEnd = 0.0f;
    float WanderStuck = 0.0f;
    float NextGaitLogTime = 0.f;
    bool bSwingPending = false;
    bool bDead = false;
    float DeathEndsAt = 0.f;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> RunAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AttackAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DeathAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ActiveAnimation;
};