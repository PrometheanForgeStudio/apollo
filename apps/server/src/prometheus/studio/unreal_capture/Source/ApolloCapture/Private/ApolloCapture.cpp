// Saves a picture of the game each time Apollo asks and hands it the input Apollo sends.
// Apollo loads this from outside the project, so nothing is added to the game.

#include "Containers/Ticker.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/FileManager.h"
#include "InputCoreTypes.h"
#include "Misc/FileHelper.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"
#include "Widgets/SViewport.h"

DEFINE_LOG_CATEGORY_STATIC(LogApollo, Log, All);

class FApolloCapture : public IModuleInterface
{
public:
	virtual void StartupModule() override
	{
		Request = FPlatformMisc::GetEnvironmentVariable(TEXT("APOLLO_SHOT_REQUEST"));
		Inputs = FPlatformMisc::GetEnvironmentVariable(TEXT("APOLLO_INPUT_REQUEST"));
		if (!Request.IsEmpty())
		{
			Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateRaw(this, &FApolloCapture::Tick));
		}
	}

	virtual void ShutdownModule() override
	{
		FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	}

private:
	FString Request;
	FString Inputs;
	FTSTicker::FDelegateHandle Ticker;
	TArray<TSharedPtr<FJsonValue>> Events;
	bool bPlaying = false;
	double Wait = 0;
	/** What to do once the wait is over: press the button, or let go. */
	TFunction<void()> Next;

	bool Tick(float Delta)
	{
		// Asked before there is a game to see: the request waits.
		if (!GEngine || !GEngine->GameViewport || !FSlateApplication::IsInitialized()
			|| !GEngine->GameViewport->GetGameViewportWidget().IsValid())
		{
			return true;
		}
		Play(Delta);
		// The request holds where to save. It is removed first, so each one is answered once.
		FString Target;
		if (IFileManager::Get().FileExists(*Request) && FFileHelper::LoadFileToString(Target, *Request))
		{
			IFileManager::Get().Delete(*Request);
			FScreenshotRequest::RequestScreenshot(Target.TrimStartAndEnd(), true, false);
		}
		return true;
	}

	void Play(float Delta)
	{
		if (!bPlaying)
		{
			FString Text;
			if (!IFileManager::Get().FileExists(*Inputs) || !FFileHelper::LoadFileToString(Text, *Inputs))
			{
				return;
			}
			Events.Reset();
			FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Events);
			bPlaying = true;
		}
		// One step a frame, so the game sees each press before its release.
		if (Wait > 0)
		{
			Wait -= Delta;
			return;
		}
		if (Next)
		{
			// Taken out first: a step may leave another.
			const TFunction<void()> Step = MoveTemp(Next);
			Next = nullptr;
			Step();
			return;
		}
		if (Events.IsEmpty())
		{
			// Gone once everything has happened: that is how Apollo knows.
			IFileManager::Get().Delete(*Inputs);
			bPlaying = false;
			return;
		}
		const TSharedPtr<FJsonObject> Event = Events[0]->AsObject();
		Events.RemoveAt(0);
		if (Event.IsValid())
		{
			Take(*Event);
		}
	}

	void Take(const FJsonObject& Event)
	{
		const FString Type = Event.GetStringField(TEXT("type"));
		if (Type == TEXT("wait"))
		{
			Wait = Event.GetNumberField(TEXT("seconds"));
		}
		else if (Type == TEXT("move") || Type == TEXT("click"))
		{
			Mouse(Event, Type == TEXT("click"));
		}
		else if (Type == TEXT("key"))
		{
			Key(Event);
		}
		else if (Type == TEXT("speed"))
		{
			// Zero pauses; anything else runs the world that much faster or slower.
			if (UWorld* World = GEngine->GameViewport->GetWorld())
			{
				const float Scale = Event.GetNumberField(TEXT("scale"));
				UGameplayStatics::SetGamePaused(World, Scale <= 0);
				UGameplayStatics::SetGlobalTimeDilation(World, Scale <= 0 ? 1.0f : Scale);
			}
		}
		else
		{
			UE_LOG(LogApollo, Error, TEXT("Apollo can't send input actions to an Unreal game: send keys."));
		}
	}

	void Mouse(const FJsonObject& Event, bool bClick)
	{
		const TSharedPtr<SViewport> Viewport = GEngine->GameViewport->GetGameViewportWidget();
		const TSharedPtr<SWindow> Window = GEngine->GameViewport->GetWindow();
		if (!Window.IsValid())
		{
			return;
		}
		const FGeometry& Geometry = Viewport->GetCachedGeometry();
		const FVector2D Fraction(Event.GetNumberField(TEXT("x")), Event.GetNumberField(TEXT("y")));
		const FVector2D Spot = Geometry.LocalToAbsolute(Geometry.GetLocalSize() * Fraction);
		const FKey Button = Event.GetStringField(TEXT("button")) == TEXT("right")
			? EKeys::RightMouseButton : EKeys::LeftMouseButton;

		const auto Arrive = [Spot]()
		{
			FSlateApplication::Get().ProcessMouseMoveEvent(
				FPointerEvent(0, Spot, Spot, TSet<FKey>(), FKey(), 0, FModifierKeysState()));
		};
		Arrive();
		if (!bClick)
		{
			return;
		}
		// As a real mouse does: it gets there, then presses, then lets go.
		const TWeakPtr<SWindow> Target = Window;
		Wait = 0.05;
		Next = [this, Target, Spot, Button, Arrive]()
		{
			const TSharedPtr<SWindow> Open = Target.Pin();
			if (!Open.IsValid())
			{
				return;
			}
			// Again: between frames Slate puts the pointer back where the machine's own cursor is.
			Arrive();
			FSlateApplication::Get().ProcessMouseButtonDownEvent(Open->GetNativeWindow(),
				FPointerEvent(0, Spot, Spot, TSet<FKey>({Button}), Button, 0, FModifierKeysState()));
			Wait = 0.05;
			Next = [Spot, Button]()
			{
				FSlateApplication::Get().ProcessMouseButtonUpEvent(
					FPointerEvent(0, Spot, Spot, TSet<FKey>(), Button, 0, FModifierKeysState()));
			};
		};
	}

	void Key(const FJsonObject& Event)
	{
		const FString Name = Event.GetStringField(TEXT("key"));
		const FKey Pressed(*Name);
		if (!Pressed.IsValid())
		{
			UE_LOG(LogApollo, Error, TEXT("Apollo: no key is called %s"), *Name);
			return;
		}
		const uint32* KeyCode = nullptr;
		const uint32* CharCode = nullptr;
		FInputKeyManager::Get().GetCodesFromKey(Pressed, KeyCode, CharCode);
		const FKeyEvent Down(Pressed, FModifierKeysState(), 0, false, CharCode ? *CharCode : 0, KeyCode ? *KeyCode : 0);
		FSlateApplication::Get().SetAllUserFocusToGameViewport();
		FSlateApplication::Get().ProcessKeyDownEvent(Down);
		Wait = Event.GetNumberField(TEXT("seconds"));
		Next = [Down]() { FSlateApplication::Get().ProcessKeyUpEvent(Down); };
	}
};

IMPLEMENT_MODULE(FApolloCapture, ApolloCapture)
