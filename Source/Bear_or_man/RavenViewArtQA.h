#pragma once
class ABearOrManCharacter;
// Opt-in nonshipping still fixture for cosmetic first-person mesh review only.
namespace RavenViewArtQA
{
    bool IsEnabled();
    void Update(ABearOrManCharacter* Player);
}
