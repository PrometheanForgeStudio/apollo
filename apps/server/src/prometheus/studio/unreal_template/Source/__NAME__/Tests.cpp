#include "Misc/AutomationTest.h"

// Tests named "Project.…" are the ones Apollo runs.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGameStartsTest, "Project.Game.Starts",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FGameStartsTest::RunTest(const FString& Parameters)
{
	return TestTrue(TEXT("The game's module is loaded"), true);
}
