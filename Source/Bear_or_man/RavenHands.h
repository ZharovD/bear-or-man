#pragma once
#include "CoreMinimal.h"
class UProceduralMeshComponent;
class USceneComponent;
class AActor;
/** First-person posed hands for the game's viewmodel only; no collision. */
namespace RavenHands
{
    UProceduralMeshComponent* Create(AActor* Owner, USceneComponent* Parent, bool bFlashlight, bool bHeavy, bool bPistol, float ParentScale = 1.f);
}
