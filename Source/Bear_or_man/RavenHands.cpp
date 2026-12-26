#include "RavenHands.h"
#include "ProceduralMeshComponent.h"
#include "KismetProceduralMeshLibrary.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Components/SceneComponent.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace
{
struct FRing
{
    FVector P;
    float R, S;
    FRing(FVector InP,float InR,float InS) : P(InP),R(InR),S(InS) {}
};
struct FSurface
{
    TArray<FVector> V,N;
    TArray<int32> I;
    TArray<FVector2D> UV;
    TArray<FLinearColor> C;
    TArray<FProcMeshTangent> T;

    // Smooth tapered elliptical rings along a curved centerline, closed at each end.
    void Tube(const TArray<FRing>& Rings, const FVector& Ref, int32 Sides=14)
    {
        if(Rings.Num()<2) return;
        const int32 Base=V.Num();
        for(int32 j=0;j<Rings.Num();++j)
        {
            const FVector Axis=(Rings[FMath::Min(j+1,Rings.Num()-1)].P-Rings[FMath::Max(j-1,0)].P).GetSafeNormal();
            FVector U=FVector::CrossProduct(Axis,Ref).GetSafeNormal();
            if(U.IsNearlyZero()) U=FVector::CrossProduct(Axis,FVector::ForwardVector).GetSafeNormal();
            if(U.IsNearlyZero()) U=FVector::RightVector;
            const FVector W=FVector::CrossProduct(Axis,U).GetSafeNormal();
            for(int32 k=0;k<Sides;++k)
            {
                const float a=2.f*PI*k/Sides;
                const float Co=FMath::Cos(a), Si=FMath::Sin(a);
                const FRing& R=Rings[j];
                V.Add(R.P+U*Co*R.R+W*Si*R.S);
                N.Add((U*Co/FMath::Max(.03f,R.R)+W*Si/FMath::Max(.03f,R.S)).GetSafeNormal());
                UV.Add(FVector2D(float(k)/Sides,float(j)/(Rings.Num()-1)));
                C.Add(FLinearColor::White);
                T.Add(FProcMeshTangent(Axis,false));
                if(j>0)
                {
                    const int32 A=Base+(j-1)*Sides+k;
                    const int32 B=Base+(j-1)*Sides+(k+1)%Sides;
                    const int32 D=Base+j*Sides+k;
                    const int32 E=Base+j*Sides+(k+1)%Sides;
                    I.Append({A,D,B,B,D,E});
                }
            }
        }
        for(int32 End=0;End<2;++End)
        {
            const int32 J=End ? Rings.Num()-1 : 0;
            const FVector Axis=(Rings[End?J:J+1].P-Rings[End?J-1:J].P).GetSafeNormal()*(End?1.f:-1.f);
            const int32 Center=V.Num();
            V.Add(Rings[J].P); N.Add(Axis); UV.Add(FVector2D(.5,.5)); C.Add(FLinearColor::White); T.Add(FProcMeshTangent(1,0,0));
            for(int32 k=0;k<Sides;++k)
            {
                const int32 A=Base+J*Sides+k, B=Base+J*Sides+(k+1)%Sides;
                if(End) I.Append({Center,B,A}); else I.Append({Center,A,B});
            }
        }
    }
    void Install(UProceduralMeshComponent* M,int32 Section)
    {
        if(V.Num()>0) M->CreateMeshSection_LinearColor(Section,V,I,N,UV,C,T,false);
    }
};
// Source mesh is original editable Blender view art. Copy into the existing PMC
// once on equip; never create a second runtime component, collision or input state.
bool InstallAuthoredHands(UProceduralMeshComponent* M,const TCHAR* Pose,const TCHAR* FlashlightArtwork=nullptr)
{
    const FString Root=TEXT("/Game/Ravenwood/ReferenceArt/HandsBS/");
    const FString Name=FlashlightArtwork?FString(FlashlightArtwork):FString::Printf(TEXT("SM_BS_Hands_%s"),Pose);
    const FString Package=Root+Name;
    if(!FPackageName::DoesPackageExist(Package)){return false;}
    UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".")+Name));
    if(!Mesh||!Mesh->bAllowCPUAccess||!Mesh->GetRenderData()||
        !Mesh->GetRenderData()->LODResources.IsValidIndex(0)||Mesh->GetNumSections(0)!=3){return false;}
    const FStaticMeshLODResources& LOD=Mesh->GetRenderData()->LODResources[0];
    const TCHAR* MaterialNames[]={TEXT("M_BS_HandSkin"),TEXT("M_BS_HandNail"),TEXT("M_BS_HandCloth")};
    FSurface Surface[3]; UMaterialInterface* Materials[3]={}; bool Seen[3]={};
    int32 Triangles=0;
    for(int32 I=0;I<LOD.Sections.Num();++I)
    {
        const FStaticMeshSection& Section=LOD.Sections[I];
        UMaterialInterface* Material=Mesh->GetMaterial(Section.MaterialIndex);
        int32 Semantic=INDEX_NONE;
        for(int32 Slot=0;Slot<3;++Slot)
        {
            if(Material&&Material->GetPathName()==Root+MaterialNames[Slot]+TEXT(".")+MaterialNames[Slot]){Semantic=Slot;break;}
        }
        if(Semantic==INDEX_NONE||Seen[Semantic]||Section.bEnableCollision){return false;}
        FSurface& S=Surface[Semantic];
        UKismetProceduralMeshLibrary::GetSectionFromStaticMesh(Mesh,0,I,S.V,S.I,S.N,S.UV,S.T);
        if(S.V.IsEmpty()||S.I.IsEmpty()||S.I.Num()%3||S.I.Num()/3!=int32(Section.NumTriangles)||
            S.N.Num()!=S.V.Num()||S.UV.Num()!=S.V.Num()||S.T.Num()!=S.V.Num()){return false;}
        for(const int32 J:S.I){if(!S.V.IsValidIndex(J)){return false;}}
        for(const FVector& V:S.V){if(V.ContainsNaN()||V.GetAbsMax()>85.0){return false;}}
        Seen[Semantic]=true;Materials[Semantic]=Material;Triangles+=S.I.Num()/3;
    }
    if(!Seen[0]||!Seen[1]||!Seen[2]||Triangles<4000||Triangles>=15000){return false;}
    M->SetCanEverAffectNavigation(false);
    for(int32 Slot=0;Slot<3;++Slot){Surface[Slot].Install(M,Slot);M->SetMaterial(Slot,Materials[Slot]);}
    for(int32 Slot=0;Slot<3;++Slot)
    {
        const FProcMeshSection* Actual=M->GetProcMeshSection(Slot);
        if(!Actual||Actual->bEnableCollision||Actual->ProcVertexBuffer.Num()!=Surface[Slot].V.Num()||
            Actual->ProcIndexBuffer.Num()!=Surface[Slot].I.Num()||M->GetMaterial(Slot)!=Materials[Slot])
        {M->ClearAllMeshSections();return false;}
    }
#if !UE_BUILD_SHIPPING
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenHandsCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HANDS_SOURCE pose=%s authored=1 source=%s sections=3 tris=%d actualPMC=1 noCollision=%d ownerOnly=%d relScale=%s"),
            Pose,*Mesh->GetPathName(),Triangles,M->GetCollisionEnabled()==ECollisionEnabled::NoCollision?1:0,M->bOnlyOwnerSee?1:0,*M->GetRelativeScale3D().ToString());
    }
#endif
    return true;
}
void Finger(FSurface& Skin,FSurface& Nail,const TArray<FVector>& P,float Width)
{
    TArray<FRing> Rings;
    for(int32 j=0;j<P.Num();++j)
    {
        const float u=float(j)/(P.Num()-1);
        const float R=Width*(j==P.Num()-1?.27f:(j==P.Num()-2?.73f:1.f-.24f*u));
        Rings.Emplace(P[j],R,R*.91f);
    }
    Skin.Tube(Rings,FVector::UpVector,12);
    // A slim natural nail plate on each fingertip.
    const FVector A=P[P.Num()-2], B=P.Last();
    const FVector Dir=(B-A).GetSafeNormal();
    const FVector Offset=FVector(0,0,-.54f*Width);
    Nail.Tube({FRing(A+Offset,Width*.47f,.14f),FRing(FMath::Lerp(A,B,.52f)+Offset,Width*.51f,.12f),FRing(B+Offset,Width*.28f,.06f)},Dir.IsNearlyZero()?FVector::RightVector:FVector::UpVector,8);
}
void Arm(FSurface& Skin,FSurface& Cloth,const FVector& Wrist,const FVector& Elbow)
{
    const FVector D=Elbow-Wrist;
    const FVector A=Wrist+D*.20, B=Wrist+D*.43;
    Skin.Tube({FRing(Wrist,2.1,1.52),FRing(A,2.35,1.8),FRing(B,2.7,2.3)},FVector::UpVector,16);
    Cloth.Tube({FRing(A,2.65,2.1),FRing(A+D*.045,2.72,2.17),FRing(B,3.2,2.55),FRing(Elbow,4.0,3.08)},FVector::UpVector,18);
}
void VerticalGrip(FSurface& Skin,FSurface& Nail,FSurface& Cloth,const FVector& P,const FVector& Elbow,float Side,float Width,float Depth)
{
    const FVector W=P+FVector(-4.3,Side*(Width+3.0),-5.0);
    const FVector Palm=P+FVector(-2.2,Side*(Width+1.6),-.5);
    Skin.Tube({FRing(W,2.0,1.5),FRing(Palm,3.15,1.55),FRing(P+FVector(0,Side*(Width+1.1),1.0),2.85,1.38),FRing(P+FVector(2.0,Side*(Width+.6),1.5),1.8,.85)},FVector::UpVector,18);
    for(int f=0;f<4;++f)
    {
        const float z=2.8f-f*1.65f;
        const float Rad=f==3?.68f:(f==0?.79f:.85f);
        Finger(Skin,Nail,{P+FVector(.25,Side*(Width+1.55),z),P+FVector(Depth+.9,Side*(Width+1.05),z+.15),P+FVector(Depth+1.05,Side*.4,z+.08),P+FVector(Depth+.50,-Side*(Width+.35),z-.26),P+FVector(Depth-.25,-Side*(Width+.55),z-.33)},Rad);
    }
    Finger(Skin,Nail,{P+FVector(-2.0,Side*(Width+1.40),1.8),P+FVector(-Depth-.6,Side*(Width+.8),3.7),P+FVector(-Depth-1.0,Side*.45,3.6),P+FVector(-Depth-.65,-Side*(Width*.75),2.65)},1.03f);
    Arm(Skin,Cloth,W,Elbow);
}
void HorizontalGrip(FSurface& Skin,FSurface& Nail,FSurface& Cloth,const FVector& P,const FVector& Elbow,float Side,float Radius)
{
    const FVector W=P+FVector(-4.5,Side*(Radius+2.7),-4.1);
    Skin.Tube({FRing(W,2.0,1.5),FRing(P+FVector(-2,Side*(Radius+1.4),-2.0),3.1,1.45),FRing(P+FVector(.5,Side*(Radius+.4),-Radius-.9),3.4,1.5),FRing(P+FVector(3.2,Side*(Radius+.1),-Radius-.6),1.68,.7)},FVector::UpVector,18);
    for(int i=0;i<4;++i)
    {
        const float x=-2.7f+i*1.75f;
        const float r=i==0?.68f:.78f;
        Finger(Skin,Nail,{P+FVector(x,Side*(Radius+.45),-Radius-.4),P+FVector(x,Side*.45,-Radius-.9),P+FVector(x,-Side*(Radius+.65),-Radius*.55),P+FVector(x,-Side*(Radius+.70),Radius*.67),P+FVector(x,-Side*(Radius*.55),Radius+.55)},r);
    }
    Finger(Skin,Nail,{P+FVector(2.7,Side*(Radius+1.20),-1.1),P+FVector(4.0,Side*(Radius+.40),.4),P+FVector(3.4,Side*(Radius+.30),Radius+.75),P+FVector(1.7,Side*.4,Radius+.85)},.97f);
    Arm(Skin,Cloth,W,Elbow);
}
}
UProceduralMeshComponent* RavenHands::Create(AActor* Owner,USceneComponent* Parent,bool bFlashlight,bool bHeavy,bool bPistol,float ParentScale)
{
    if(!Owner || !Parent) return nullptr;
    auto* M=NewObject<UProceduralMeshComponent>(Owner);
    M->SetupAttachment(Parent);
    M->SetRelativeScale3D(FVector(1.f/FMath::Max(.01f,ParentScale)));
    M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    M->SetGenerateOverlapEvents(false);
    M->SetCastShadow(false);
    M->SetOnlyOwnerSee(true);
    M->RegisterComponent();
    const TCHAR* Pose=bFlashlight?TEXT("Flashlight"):bHeavy?TEXT("Heavy"):bPistol?TEXT("Pistol"):TEXT("Long");
    if(!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHands")))
    {
        // Flashlight visual only. Keep the four accepted BS meshes unmodified.
        // Missing/invalid organic art falls back to the exact accepted BS
        // flashlight hand, then the original procedural fallback if needed.
        if(bFlashlight&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyFlashlightHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BW_Hands_FlashlightOrganic"))){return M;}
        // Long visual hand art only, with independent opt-out to the
        // accepted BS Long art. Keep the existing BW flashlight choice above
        // and every other pose, attachment, animation and gameplay untouched.
        if(!bFlashlight&&!bHeavy&&!bPistol&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyLongHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BX_Hands_LongOrganic"))){return M;}
        // Existing Pistol-designated decorative hand pose only. Independent
        // opt-out to accepted BS art, with BW and BX choices above unchanged.
        if(!bFlashlight&&!bHeavy&&bPistol&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyPistolHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BY_Hands_PistolOrganic"))){return M;}
        // Existing Heavy-designated decorative hand pose only. Independent
        // opt-out to accepted BS art, with BW, BX and BY choices above unchanged.
        if(!bFlashlight&&bHeavy&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHeavyHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BZ_Hands_HeavyOrganic"))){return M;}
        if(InstallAuthoredHands(M,Pose)){return M;}
    }
#if !UE_BUILD_SHIPPING
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenHandsCheck")))
    {UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HANDS_SOURCE pose=%s authored=0 legacy=1 relScale=%s"),Pose,*M->GetRelativeScale3D().ToString());}
#endif
    FSurface Skin,Nail,Cloth;
    if(bFlashlight) HorizontalGrip(Skin,Nail,Cloth,FVector(-3,0,0),FVector(-38,6,-23),1.f,1.85f);
    else if(bHeavy)
    {
        VerticalGrip(Skin,Nail,Cloth,FVector(-11,0,-5),FVector(-53,9,-25),1.f,3.6f,3.7f);
        HorizontalGrip(Skin,Nail,Cloth,FVector(12.5,0,3.3),FVector(-50,-18,-28),-1.f,4.4f);
    }
    else
    {
        VerticalGrip(Skin,Nail,Cloth,FVector(-6,0,-8),FVector(-35,9,-24),1.f,2.0f,2.65f);
        if(bPistol)
            VerticalGrip(Skin,Nail,Cloth,FVector(-3.2,-1.2,-8.8),FVector(-33,-17,-26),-1.f,1.6f,2.1f);
        else
            HorizontalGrip(Skin,Nail,Cloth,FVector(9,0,-.6),FVector(-33,-18,-24),-1.f,2.85f);
    }
    Skin.Install(M,0); Nail.Install(M,1); Cloth.Install(M,2);
    if(auto* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
    {
        const FLinearColor Palette[]={FLinearColor(.54,.32,.23),FLinearColor(.65,.39,.33),FLinearColor(.062,.075,.062)};
        for(int32 i=0;i<3;++i)
        {
            auto* Mat=UMaterialInstanceDynamic::Create(Base,M);
            Mat->SetVectorParameterValue(TEXT("Color"),Palette[i]);
            M->SetMaterial(i,Mat);
        }
    }
    return M;
}
