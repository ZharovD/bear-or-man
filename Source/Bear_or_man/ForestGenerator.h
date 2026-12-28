// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TimerManager.h"
#include "RavenForestAudio.h"
#include "RavenEscapeObjective.h"
#include "ForestGenerator.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UPrimitiveComponent;
class UStaticMeshComponent;
class ABearOrManCharacter;
struct FhcPickupFixture;

/**
 * Процедурная генерация леса вокруг точки старта игрока.
 *
 * Создаётся один раз при старте игры и строит:
 *  - травяную землю (плиты),
 *  - ели и лиственные деревья (ствол + ярусы кроны),
 *  - кусты, камни и поваленные стволы.
 *
 * Всё рисуется через Instanced Static Mesh — сотни деревьев стоят один-два вызова отрисовки.
 */
UCLASS()
class BEAR_OR_MAN_API AForestGenerator : public AActor
{
	GENERATED_BODY()

public:
	AForestGenerator();

	/** Создаёт лес вокруг точки, если его ещё нет. Возвращает существующий или новый генератор. */
	static AForestGenerator* SpawnIfNeeded(UWorld* World, const FVector& Center);

	/** Лес в этом мире (может быть nullptr) */
	static AForestGenerator* Get(const UObject* WorldContext);

    // Non-reflected, read-only audio classification of an actual grounded floor hit.
    int32 GetForestAudioSeed() const { return Rng.GetInitialSeed(); }
    RavenForestAudio::FSurfaceSample SampleForestAudio(const FVector& WorldFoot) const;
    // Optional escape uses existing landmarks and current streamed physical props.
    bool GetEscapePlan(const FVector& Origin,RavenEscape::FSite& Note,RavenEscape::FSite& Radio) const;
    bool FindEscapeSite(RavenEscape::ERole RequestedRole,const FVector& From,const FIntPoint& Exclude,RavenEscape::FSite& Out) const;
    bool IsEscapeSiteUnavailable(const RavenEscape::FSite& Site) const;
    bool GetEscapeTargetForSite(const RavenEscape::FSite& Site,RavenEscape::FTarget& Out) const;
    bool IsEscapeTargetCurrent(const RavenEscape::FTarget& Target) const;
    bool FindEscapeTargetInReach(const ABearOrManCharacter* Player,float Range,RavenEscape::FTarget& Out) const;

    /** Отметить, что находка домика охотника (слот 0 — дробовик, 1 — сигареты, 2 — фонарик) подобрана */
    void MarkHunterCabinLootTaken(int32 Slot);

#if !UE_BUILD_SHIPPING
    bool PrepareEscapeSiteForQA(const RavenEscape::FSite& Site,RavenEscape::FTarget& Out,bool bReload);
    bool FindEscapeBacksideForQA(const ABearOrManCharacter* Player,const RavenEscape::FTarget& Target,FVector& Out) const;
#endif

	/** Радиус, в котором растут деревья, см */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Forest")
	float ForestRadius;

	/** Радиус чистой поляны вокруг старта, см */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Forest")
	float ClearingRadius;

	/** До этого радиуса лес редкий, дальше — густой, см */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Forest")
	float SparseOuterRadius;

	/** 0 — случайный сид на каждый запуск, иначе фиксированный */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Forest")
	int32 Seed;

	/** Яркость «луны»: направленный свет карты приглушается до этого значения */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Forest|Night")
	float MoonLightIntensity;

	/** Плотность ночного тумана */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Forest|Night")
	float NightFogDensity;

protected:
	/** Строит лес вокруг указанной точки */
	void Generate(const FVector& Center);

	void BuildGround();
	bool IsReliefTile(const FVector2D& Position) const;
	TMap<FIntPoint, float> ReliefTiles;
    // Dry pits and ditches are heights in the terrain itself, not inserted meshes.
    TMap<FIntPoint, FVector4> CarvedRelief;
	float RawGroundHeight(const FVector2D& Position) const;
	float GroundHeightAt(const FVector2D& Position) const;
	void BuildContouredSurface();
	void BuildForest();
	void BuildDetails();

    struct FStreamTile
    {
        TArray<TWeakObjectPtr<UActorComponent>> Parts;
        int32 Trees = 0;
        bool bEscapeAnchorTried=false;
        RavenEscape::FTarget EscapeTarget;
        TWeakObjectPtr<UProceduralMeshComponent> EscapeGround;
#if !UE_BUILD_SHIPPING
        TOptional<FTransform> ColdCampTracePlan;
        double ColdCampTraceResidual=0.0;
#endif
    };
    void CollectEscapeSites(const FVector& Origin,TArray<RavenEscape::FSite>& Out) const;
    bool IsEscapeTerrain(const FStreamTile& Tile,const UPrimitiveComponent* Component) const;
    TArray<TWeakObjectPtr<UProceduralMeshComponent>> EscapeNearGround;
    TWeakObjectPtr<UMaterialInterface> EscapeNearGroundMaterial;
    void TryInstallEscapeProp(FStreamTile& Tile,const FIntPoint& Key,const FTransform& Landmark,
        const FVector2D& Footprint,bool bLookout,UStaticMeshComponent* Model);
    void StartForestStreaming();
    void UpdateForestStreaming();
    void PlanNearLandmarks();
    bool TryLandmarkGround(const FVector2D& P, const FRotator& Rotation, const FVector2D& Footprint, float Grade, FTransform& Placement) const;
    struct FNearLandmark
    {
        bool bFound = false, bGradeSeat = false;
        FIntPoint Tile = FIntPoint::ZeroValue;
        FTransform Placement = FTransform::Identity;
    };
    FNearLandmark NearLandmarks[2];
    bool FindLandmark(FIntPoint Key, FTransform& Placement, FVector2D& Footprint, bool& bLookout) const;
    void PrintLandmarkCheck() const;

    // --- Домик охотника: сюжетный домик рядом со стартом, переезжает ближе, если не найден ---
    void StartHunterCabinQuest();
    void UpdateHunterCabinQuest();
    bool RelocateHunterCabinNear(const FVector& WorldAround, float CurrentDistance);
    void AddHunterCabinLamps(UStaticMeshComponent* Model, TArray<TWeakObjectPtr<UActorComponent>>& Parts);
    void SpawnHunterCabinLoot(FIntPoint Key, const FTransform& Placement);
    void ClearTileLoot(FIntPoint Key);
#if !UE_BUILD_SHIPPING
    // QA-фикстура подбора лута в домике (только !Shipping): пошаговый обход находок через реальный E-подбор.
    void RunHunterCabinPickupFixture(TSharedRef<FhcPickupFixture> State);
    TSharedPtr<FhcPickupFixture> PickupFixture;
#endif
    /** Подобранные находки домика (0 — дробовик, 1 — сигареты, 2 — фонарик): не возрождаются при пересборке тайла */
    bool HunterCabinLootTaken[3] = { false, false, false };
    FTimerHandle HunterCabinTimer;
    bool bHunterCabinQuestActive = false;
    bool bHunterCabinFound = false;
    float HunterCabinNotFoundTime = 0.0f;
    float HunterCabinRadius = 0.0f;
    int32 HunterCabinRelocateAttempt = 0;
    float HunterCabinRelocateDelay = 60.0f;
    TMap<FIntPoint, TArray<TWeakObjectPtr<AActor>>> TileLoot;
    void BuildStreamTile(FIntPoint Key);
    void RemoveStreamTile(FIntPoint Key);

    FTimerHandle StreamTimer;
    TMap<FIntPoint, FStreamTile> StreamTiles;
    FIntPoint LastStreamCenter = FIntPoint(MAX_int32, MAX_int32);
    TArray<FIntPoint> PendingStreamRemoval;
    bool bStreamWindowFilled = false;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamEscapeNote;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamEscapeRadio;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMesh>> StreamTrees;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamCollision;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamBrokenSnag;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamHookSnag;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamFern;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamSenescentFern;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamColdCampTrace;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamRock;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMesh>> StreamShrubs;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamDAJuvenile;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamDeadfall;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMesh>> MushroomMeshes;
    void BuildMushroomDetails();
    bool MushroomFloorSafe(const FVector2D& P, float& Height) const;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> StreamGround;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> StreamGrass;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> StreamDampRoots;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> StreamDampTrunk;

	/** Ночная атмосфера для хоррор-леса: тусклая «луна», чёрное небо, туман */
	void ApplyNightAtmosphere();

	/** Создаёт батч инстансов с нужным мешем, материалом и коллизией */
	UInstancedStaticMeshComponent* CreateBatch(const TCHAR* Name, UStaticMesh* Mesh,
		UMaterialInterface* Material, bool bBlocksMovement, bool bBlocksShots, bool bHierarchical = false);

	/** Плоская цветная краска для кроны/камней */
	UMaterialInterface* MakePlainMaterial(const FLinearColor& Color);

	void AddTrunk(const FVector2D& Position, float Radius, float Height);
	void AddFir(const FVector2D& Position, FRandomStream& Rng);
	void AddBroadleaf(const FVector2D& Position, FRandomStream& Rng);

	UPROPERTY(Transient)
	TArray<UInstancedStaticMeshComponent*> Batches;

	UPROPERTY(Transient)
	TArray<UMaterialInstanceDynamic*> PlainMaterials;

	// Батчи, к которым добавляются инстансы
	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* GroundBatch;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* TrunkBatch;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* FirBatchA;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* FirBatchB;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* LeafBatchA;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* LeafBatchB;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* BushBatch;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* RockBatch;

	UPROPERTY(Transient)
	UInstancedStaticMeshComponent* LogBatch;

	/** Центр леса (мировая точка старта) */
	FVector Center;

	/** Верхняя плоскость земли, см */
	float GroundZ;

	FRandomStream Rng;

	/** Уже занятые деревьями точки (для минимального расстояния) */
	TArray<FVector2D> TreeSpots;
    // Diagnostic roots only populated for -RavenCapture=6.
    TArray<FVector4> RootCaptureTargets;
	TArray<float> TreeRadii;
    TArray<TWeakObjectPtr<UProceduralMeshComponent>> AudioNearWaterMeshes;
};
