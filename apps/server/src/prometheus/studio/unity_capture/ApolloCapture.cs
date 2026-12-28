// Saves a picture of the game each time Apollo asks and hands it the input Apollo sends.
// Apollo copies this into its own copy of the project, so nothing is added to the game.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
#endif

public class ApolloCapture : MonoBehaviour
{
    [Serializable]
    class Given
    {
        public string type;
        public float x, y, seconds, scale;
        public string button, key;
    }

    [Serializable]
    class Batch
    {
        public Given[] events;
    }

    [Serializable]
    class Heard
    {
        public float fps, loudest_db;
        public List<string> sounds;
    }

    string shots, inputs;
    float loudest = -200f;
    readonly HashSet<string> sounds = new HashSet<string>();
    readonly float[] samples = new float[256];

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    static void Attach()
    {
        var request = Environment.GetEnvironmentVariable("APOLLO_SHOT_REQUEST");
        if (string.IsNullOrEmpty(request)) return;
        // The copy saves under Apollo's own company name: the person's saves are elsewhere.
        if (Environment.GetEnvironmentVariable("APOLLO_FRESH") == "1" && Application.companyName == "ApolloRuns")
        {
            PlayerPrefs.DeleteAll();
            if (Directory.Exists(Application.persistentDataPath))
                foreach (var file in Directory.GetFiles(Application.persistentDataPath, "*", SearchOption.AllDirectories))
                    if (!file.EndsWith("Player.log")) File.Delete(file);
        }
        if (int.TryParse(Environment.GetEnvironmentVariable("APOLLO_SEED"), out var seed))
            UnityEngine.Random.InitState(seed);
        Application.runInBackground = true;
        var made = new GameObject("ApolloCapture");
        DontDestroyOnLoad(made);
        var capture = made.AddComponent<ApolloCapture>();
        capture.shots = request;
        capture.inputs = Environment.GetEnvironmentVariable("APOLLO_INPUT_REQUEST");
    }

    IEnumerator Start()
    {
#if ENABLE_INPUT_SYSTEM
        // The window Apollo plays is seldom the one in front.
        InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
#endif
        while (true)
        {
            if (File.Exists(inputs))
            {
                var batch = JsonUtility.FromJson<Batch>("{\"events\":" + File.ReadAllText(inputs) + "}");
                foreach (var given in batch.events) yield return Take(given);
                // Gone once everything has happened: that is how Apollo knows.
                File.Delete(inputs);
            }
            yield return null;
        }
    }

    void Update()
    {
        AudioListener.GetOutputData(samples, 0);
        var peak = 0f;
        foreach (var sample in samples) peak = Mathf.Max(peak, Mathf.Abs(sample));
        if (peak > 0) loudest = Mathf.Max(loudest, 20f * Mathf.Log10(peak));
        if (Time.frameCount % 6 == 0)
            foreach (var source in FindObjectsByType<AudioSource>(FindObjectsInactive.Exclude))
                if (source.isPlaying) sounds.Add(source.clip != null ? source.clip.name : source.name);
        if (!File.Exists(shots)) return;
        // The request holds where to save. It is removed first, so each one is answered once.
        var target = File.ReadAllText(shots).Trim();
        File.Delete(shots);
        // Before the picture: Apollo reads it once the picture is there.
        var heard = new Heard
        {
            fps = Mathf.Round(1f / Mathf.Max(Time.unscaledDeltaTime, 0.0001f)),
            loudest_db = Mathf.Round(loudest * 10f) / 10f,
            sounds = new List<string>(sounds),
        };
        File.WriteAllText(target + ".json", JsonUtility.ToJson(heard));
        sounds.Clear();
        loudest = -200f;
        ScreenCapture.CaptureScreenshot(target);
    }

#if ENABLE_INPUT_SYSTEM
    Mouse ours;

    // Apollo's own mouse, with the machine's turned off: the person's doesn't play along.
    Mouse Own()
    {
        if (ours != null) return ours;
        var real = new List<InputDevice>();
        foreach (var device in InputSystem.devices)
            if (device is Mouse) real.Add(device);
        ours = InputSystem.AddDevice<Mouse>("ApolloMouse");
        foreach (var device in real) InputSystem.DisableDevice(device);
        ours.MakeCurrent();
        return ours;
    }
#endif

    IEnumerator Take(Given given)
    {
        if (given.type == "wait") yield return new WaitForSecondsRealtime(given.seconds);
        else if (given.type == "speed") Time.timeScale = given.scale;
        else if (given.type == "action")
            Debug.LogError("Apollo can't send input actions to a Unity game: send keys and clicks.");
#if ENABLE_INPUT_SYSTEM
        else if (given.type == "move" || given.type == "click")
        {
            var mouse = Own();
            var spot = new Vector2(given.x * Screen.width, (1f - given.y) * Screen.height);
            InputSystem.QueueStateEvent(mouse, new MouseState { position = spot });
            yield return null;
            if (given.type != "click") yield break;
            var button = given.button == "right" ? MouseButton.Right : MouseButton.Left;
            InputSystem.QueueStateEvent(mouse, new MouseState { position = spot }.WithButton(button));
            yield return new WaitForSecondsRealtime(0.05f);
            InputSystem.QueueStateEvent(mouse, new MouseState { position = spot });
            yield return null;
        }
        else if (given.type == "key")
        {
            if (!Enum.TryParse(given.key, true, out Key key))
            {
                Debug.LogError("Apollo: no key is called " + given.key);
                yield break;
            }
            var keyboard = Keyboard.current ?? InputSystem.AddDevice<Keyboard>();
            InputSystem.QueueStateEvent(keyboard, new KeyboardState(key));
            yield return new WaitForSecondsRealtime(given.seconds);
            InputSystem.QueueStateEvent(keyboard, new KeyboardState());
            yield return null;
        }
#else
        else Debug.LogError("This game uses Unity's old Input Manager, which takes no sent input: "
            + "Apollo can picture it, not play it.");
#endif
    }
}
