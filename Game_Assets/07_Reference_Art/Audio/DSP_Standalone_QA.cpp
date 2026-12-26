#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
#include <cstdio>
#include <chrono>
#include <cassert>
using int16=int16_t; using int32=int32_t; using uint8=uint8_t;
constexpr float PI=3.14159265358979323846f;
using TCHAR=char;
#define TEXT(x) x
template<class T> struct TArray:std::vector<T>{void SetNumUninitialized(int N){this->resize(N);} int Num()const{return (int)this->size();}};
struct FMath {
  static float Min(float a,float b){return std::min(a,b);}
  static float Exp(float a){return std::exp(a);}
  static float Sin(float a){return std::sin(a);}
  static float Clamp(float x,float a,float b){return std::clamp(x,a,b);}
  static int RoundToInt(float x){return (int)std::round(x);}
};
struct FRandomStream{
    uint32_t Seed;
    explicit FRandomStream(uint32_t s):Seed(s){}
    float FRand(){Seed=Seed*196314165u+907633515u; uint32_t bits=0x3f800000u|(Seed>>9); float r;std::memcpy(&r,&bits,4);return r-1;}
    double FRandRange(double a,double b){return a+(b-a)*FRand();}
};
enum class ESurface:uint8{DryLitter,DampSoil,Stone,ShallowWater};
struct FSurfaceSample{ESurface Surface=ESurface::DryLitter;float Foliage=0;float WaterDepthCm=0;};
        constexpr int32 Rate = 24000;
        enum class EEvent : uint8 { Branch, Leaves, Wood, Gust };

        const TCHAR* SurfaceName(ESurface S)
        {
            switch (S)
            {
            case ESurface::DampSoil: return TEXT("damp");
            case ESurface::Stone: return TEXT("stone");
            case ESurface::ShallowWater: return TEXT("water");
            default: return TEXT("dry");
            }
        }

        const TCHAR* EventName(EEvent E)
        {
            switch (E)
            {
            case EEvent::Branch: return TEXT("branch");
            case EEvent::Leaves: return TEXT("leaves");
            case EEvent::Wood: return TEXT("wood");
            default: return TEXT("gust");
            }
        }

        float Grain(float T, float Offset, float Decay, float Attack = 1000.0f)
        {
            if (T < Offset) { return 0.0f; }
            const float Q = T - Offset;
            return FMath::Min(1.0f, Q * Attack) * FMath::Exp(-Q * Decay);
        }

        float Bell(float T, float Start, float Length)
        {
            const float Q = (T - Start) / Length;
            if (Q <= 0.0f || Q >= 1.0f) { return 0.0f; }
            return FMath::Sin(PI * Q);
        }

        // All samples are synthesized at the point of use from independently seeded noise.
        // No imported music, no tones arranged into melodies, no external recordings.
        TArray<int16> MakeFootstep(const FSurfaceSample& Surface, FRandomStream& Rng)
        {
            const bool bWater = Surface.Surface == ESurface::ShallowWater;
            const int32 Count = bWater ? 6480 : 5040;
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float BootHz = Rng.FRandRange(82.0f, 115.0f);
            const float Settle = Rng.FRandRange(0.041f, 0.085f);
            const float Drag = Rng.FRandRange(0.090f, 0.128f);
            const float Foliage = FMath::Clamp(Surface.Foliage, 0.0f, 1.0f);
            float Low = 0.0f, Mid = 0.0f, Fast = 0.0f, Previous = 0.0f;
            for (int32 I = 0; I < Count; ++I)
            {
                const float T = static_cast<float>(I) / Rate;
                const float N = Rng.FRandRange(-1.0f, 1.0f);
                Low += (N - Low) * 0.052f;
                Mid += (N - Mid) * 0.18f;
                Fast += (N - Fast) * 0.62f;
                const float High = Fast - Mid;
                const float Air = N - Previous;
                Previous = N;
                const float Boot = (0.25f * FMath::Sin(2.0f * PI * BootHz * T) + 0.27f * Low);
                float Value = 0.0f;
                switch (Surface.Surface)
                {
                case ESurface::DampSoil:
                    Value = Boot * Grain(T, 0.0f, 29.0f) +
                        (0.76f * (Mid - Low) + 0.18f * High) *
                        (0.58f * Grain(T, 0.009f, 46.0f) + 0.41f * Grain(T, Settle, 24.0f, 150.0f));
                    break;
                case ESurface::Stone:
                    Value = Boot * Grain(T, 0.0f, 49.0f) + 0.70f * High *
                        (Grain(T, 0.005f, 105.0f) + 0.40f * Grain(T, Settle, 88.0f)) +
                        0.13f * Air * Grain(T, Drag, 60.0f);
                    break;
                case ESurface::ShallowWater:
                {
                    const float Depth = FMath::Clamp(Surface.WaterDepthCm / 32.0f, 0.12f, 1.0f);
                    Value = Boot * Grain(T, 0.0f, 37.0f) * 0.60f + (0.78f * High + 0.41f * (Mid - Low)) *
                        (0.82f * Grain(T, 0.012f, 24.0f, 350.0f) + 0.50f * Grain(T, Settle, 35.0f) +
                         0.24f * Grain(T, Drag, 24.0f)) * (0.55f + Depth * 0.45f);
                    Value += 0.12f * Air * (Grain(T, 0.126f, 72.0f) + 0.44f * Grain(T, 0.175f, 65.0f));
                    break;
                }
                default:
                    Value = Boot * Grain(T, 0.0f, 39.0f) +
                        (Fast - Low) * (0.67f * Grain(T, 0.007f, 83.0f) +
                        0.38f * Grain(T, Settle, 91.0f) + 0.19f * Grain(T, Drag, 54.0f));
                    break;
                }
                // Clothing brushing tall grass is a quiet broad-band tail, not an extra voice.
                if (!bWater)
                {
                    Value += Foliage * (0.21f * High + 0.055f * Air) *
                        (Bell(T, 0.014f, 0.105f) + 0.48f * Bell(T, 0.085f, 0.077f));
                }
                const float Tail = FMath::Min(1.0f, static_cast<float>(Count - 1 - I) / 280.0f);
                PCM[I] = static_cast<int16>(FMath::Clamp(Value * Tail, -1.0f, 1.0f) * 23000.0f);
            }
            return PCM;
        }

        TArray<int16> MakeEvent(EEvent Kind, FRandomStream& Rng)
        {
            const float Length = Kind == EEvent::Gust ? 3.2f :
                Kind == EEvent::Branch ? 0.75f : Kind == EEvent::Leaves ? 1.3f : 1.55f;
            const int32 Count = FMath::RoundToInt(Length * Rate);
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float P1 = Rng.FRandRange(0.06f, 0.13f), P2 = Rng.FRandRange(0.25f, 0.35f);
            const float P3 = Rng.FRandRange(0.39f, 0.48f), P4 = Rng.FRandRange(0.70f, 0.85f);
            float Low = 0.0f, Mid = 0.0f, Fast = 0.0f, Phase = 0.0f;
            const float CreakRate = Rng.FRandRange(62.0f, 115.0f);
            for (int32 I = 0; I < Count; ++I)
            {
                const float T = static_cast<float>(I) / Rate;
                const float N = Rng.FRandRange(-1.0f, 1.0f);
                Low += (N - Low) * 0.017f;
                Mid += (N - Mid) * 0.13f;
                Fast += (N - Fast) * 0.58f;
                const float High = Fast - Mid;
                float Value = 0.0f;
                switch (Kind)
                {
                case EEvent::Branch:
                    Value = (0.73f * High + 0.67f * Mid) *
                        (Grain(T, P1, 125.0f) + 0.61f * Grain(T, P1 + 0.027f, 79.0f) +
                         0.44f * Grain(T, P2, 67.0f)) + 0.22f * High * Bell(T, P2, 0.27f);
                    break;
                case EEvent::Leaves:
                    Value = (0.75f * High + 0.30f * Mid) *
                        (0.75f * Bell(T, P1, 0.31f) + 0.42f * Bell(T, P3, 0.24f) +
                         0.58f * Bell(T, P4, 0.40f));
                    break;
                case EEvent::Wood:
                    Phase += 2.0f * PI * (CreakRate + 110.0f * Low + 15.0f * T) / Rate;
                    Value = (0.19f * FMath::Sin(Phase) * (1.0f + 2.0f * Mid) + 0.57f * Mid + 0.15f * High) *
                        (Bell(T, P1, 0.64f) + 0.63f * Bell(T, P4, 0.60f)) +
                        0.36f * High * Grain(T, P4, 55.0f);
                    break;
                case EEvent::Gust:
                    Value = (0.7f * Mid + 1.7f * Low + 0.24f * High) *
                        (0.65f * Bell(T, 0.0f, Length) + 0.19f * Bell(T, 0.7f, 1.65f)) +
                        0.15f * High * (Bell(T, 0.65f, 0.46f) + Bell(T, 1.3f, 0.69f));
                    break;
                }
                const float Tail = FMath::Min(1.0f, static_cast<float>(Count - 1 - I) / 420.0f);
                PCM[I] = static_cast<int16>(FMath::Clamp(Value * Tail, -1.0f, 1.0f) * 23500.0f);
            }
            return PCM;
        }


static void Stats(const char* label, const TArray<int16>& p, float ms){
  double power=0,mad=0; int peak=0, prev=0, clips=0;
  for(int x:p){power+=(double)x*x; mad+=std::abs(x-prev);prev=x;peak=std::max(peak,std::abs(x));clips+=std::abs(x)>=23000;}
  double rms=std::sqrt(power/p.size())/32768;
  printf("%s samples=%d peak=%.4f rmsDb=%.2f first=%d last=%d clip_limit=%d mean_abs_delta=%.1f ms=%.2f\n",label,p.Num(),peak/32768.,20*std::log10(rms),p.front(),p.back(),clips,mad/p.size(),ms);
  assert(peak>200&&peak<=23500&&p.front()==0&&p.back()==0&&rms>.003);
}
int main(){
  using Clock=std::chrono::steady_clock;
  for(auto kind:{ESurface::DryLitter,ESurface::DampSoil,ESurface::Stone,ESurface::ShallowWater}){
    for(float foliage:{0.0f,1.0f}){
      FRandomStream r(314159);FSurfaceSample s{kind,foliage,17.f};auto t=Clock::now();
      auto p=MakeFootstep(s,r);auto ms=std::chrono::duration<float,std::milli>(Clock::now()-t).count();Stats(SurfaceName(kind),p,ms);
      FRandomStream same(314159);auto p2=MakeFootstep(s,same);assert(p==p2);
    }
  }
  for(auto kind:{EEvent::Branch,EEvent::Leaves,EEvent::Wood,EEvent::Gust}){
    FRandomStream r(314159);auto t=Clock::now();auto p=MakeEvent(kind,r);
    auto ms=std::chrono::duration<float,std::milli>(Clock::now()-t).count();Stats(EventName(kind),p,ms);
    FRandomStream same(314159);auto p2=MakeEvent(kind,same);assert(p==p2);
  }
  printf("DETERMINISTIC_DSP_QA PASS\n");
}
