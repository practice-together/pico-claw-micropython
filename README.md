# 🦀 PicoClaw — Agentic AI Framework for Raspberry Pi Pico W

**An OpenClaw-inspired autonomous AI agent framework running on MicroPython, designed for the [GeeekPi Pico Breadboard Kit](https://github.com/geeekpi/pico_breadboard_kit).**

PicoClaw brings the agentic AI paradigm — tool use, skill-based orchestration, and autonomous decision-making — down from cloud servers to a ~$6 microcontroller. Instead of a terminal or chat window, your agent sees the world through a joystick, buttons, and a touchscreen, and acts through LEDs, a buzzer, and a 3.5" TFT display.

---

## What It Does

PicoClaw turns a Raspberry Pi Pico W into a local-first AI agent that can:

- **Reason and act** by calling an LLM API (e.g. Kimi-K2, Claude, GPT) over Wi-Fi and executing multi-step workflows based on the response
- **Use skills** — modular, self-describing capabilities the agent can invoke on-demand (reading sensors, controlling outputs, fetching data)
- **Interact physically** — accept input via the joystick (WIP), buttons, and capacitive touchscreen (WIP); provide feedback via the TFT display, RGB LED, buzzer, and indicator LEDs
- **Run autonomously** — boot up, connect to Wi-Fi, and begin its agent loop without a host computer attached

Unlike cloud-hosted chatbots, PicoClaw runs entirely on-device. The only network calls are outbound API requests to your configured LLM provider. Conversation state, skill definitions, and configuration all live on the Pico's flash filesystem.

---

## Hardware

PicoClaw targets the **GeeekPi Pico Breadboard Kit**, which bundles a Raspberry Pi Pico W with the following peripherals on a single PCB:

| Component | Connection | Pin(s) |
|---|---|---|
| 3.5" TFT Display (320×480, ST7796SU1) | SPI0 | CLK: GP2, DIN: GP3, CS: GP5, DC: GP6, RST: GP7 |
| Capacitive Touch Screen | I2C0 | SDA: GP8, SCL: GP9 |
| Buzzer | Digital | GP13 |
| Joystick (2-axis) | ADC | X: ADC0, Y: ADC1 |
| Button 1 | Digital | GP15 |
| Button 2 | Digital | GP14 |
| RGB LED (WS2812) | PIO | GP12 |
| LED D1 | Digital | GP16 |
| LED D2 | Digital | GP17 |
| LED D3 | Power | 3V3 |
| LED D4 | Power | 5V |

No soldering, no jumper wires — plug in the Pico W and you have a complete agent I/O platform.

---

## Architecture

PicoClaw follows the same conceptual model as OpenClaw, adapted for microcontroller constraints:

```
┌─────────────────────────────────────────────────────┐
│                   PicoClaw Agent                    │
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐   │
│  │ Agent    │  │ Skill    │  │ Hardware         │   │
│  │ Loop     │──│ Registry │  │ Abstraction      │   │
│  │          │  │          │  │ (LCD, LEDs, etc) │   │
│  └────┬─────┘  └────┬─────┘  └────────┬─────────┘   │
│       │              │                 │            │
│       ▼              ▼                 ▼            │
│  ┌──────────────────────────────────────────────┐   │
│  │              MicroPython Runtime              │  │
│  │         (Raspberry Pi Pico W / RP2040)        │  │
│  └──────────────────────────────────────────────┘   │
│                       │                             │
│                   Wi-Fi ↕                           │
│               LLM API (Claude/GPT)                  │
└─────────────────────────────────────────────────────┘
```

### Core Components

**`boot.py`** — Wi-Fi connection and system initialization. Runs once on power-up to join the configured network before handing off to `main.py`.

**`config.py`** — All runtime configuration: Wi-Fi credentials, LLM API endpoint and key, hardware pin mappings, and agent personality/system prompt.

**`main.py`** — The entry point. Initializes hardware drivers, loads the skill registry, and starts the agent loop.

**`framework/`** — The core agent engine:
- Agent loop — the sense → think → act cycle that polls inputs, builds prompts, calls the LLM, parses tool-use responses, and dispatches skill executions
- LLM client — minimal HTTP client for streaming or non-streaming completions over `urequests` / raw sockets
- Skill loader — discovers and registers available skills from the `skills/` directory
- Display driver — ST7796 SPI driver for rendering agent output, status, and UI to the 3.5" TFT
- Input manager — unified polling for joystick, buttons, and touch events
- Hardware drivers — buzzer, WS2812 RGB LED, and GPIO LED control

**`skills/`** — Modular agent capabilities. Each skill is a self-contained MicroPython module that the agent can invoke via tool-use. Skills can control hardware, perform calculations, make HTTP requests, or compose other skills.

### Agent Loop

The core loop follows the OpenClaw pattern, simplified for single-threaded cooperative execution on the RP2040:

1. **Sense** — Poll joystick, buttons, and touchscreen for user input
2. **Prompt** — Assemble a context window from the system prompt, available skill descriptions, conversation history, and the current input
3. **Think** — Send the prompt to the configured LLM API over Wi-Fi
4. **Act** — Parse the response for tool-use blocks; dispatch matching skills; render text output to the LCD
5. **Feedback** — Use LEDs and buzzer for status indication (thinking, success, error)
6. **Loop** — Repeat

Because the Pico W has only 264 KB of RAM, PicoClaw aggressively manages context: conversation history is truncated to a rolling window, and skill descriptions use the metadata-only injection pattern (short summaries in the system prompt, full details loaded only when invoked).

---

## Skills

Skills are the agent's capabilities — analogous to OpenClaw skills or Tia Bot SKILL.md files. Each skill is a Python module in the `skills/` directory that exposes:

- A **description** (injected into the system prompt so the LLM knows it exists)
- A **schema** (parameters the LLM must provide when invoking the skill)
- An **execute** function (runs on the Pico when the LLM calls the tool)

Example built-in skills:

| Skill | Description |
|---|---|
| `led_control` | Turn individual LEDs or the RGB LED on/off, set colors |
| `buzzer_tone` | Play a frequency on the buzzer for a given duration |
| `display_text` | Render text or status messages on the TFT screen |
| `read_joystick` | Return the current joystick X/Y position |
| `http_fetch` | Make an outbound HTTP GET/POST request and return the response |
| `timer_set` | Set a one-shot or repeating timer callback |

Adding a new skill is as simple as dropping a `.py` file in the `skills/` directory — the framework discovers it at boot.

---

## Getting Started

### Prerequisites

- Raspberry Pi Pico W
- [GeeekPi Pico Breadboard Kit](https://github.com/geeekpi/pico_breadboard_kit)
- MicroPython firmware for Pico W ([download](https://micropython.org/download/RPI_PICO_W/))
- An LLM API key (Anthropic Claude or OpenAI)
- [Thonny IDE](https://thonny.org/) or [MicroPico VS Code extension](https://github.com/paulober/MicroPico)

### Installation

1. **Flash MicroPython** — Hold BOOTSEL, plug in the Pico W, and drag the `.uf2` file onto the mounted drive.

2. **Clone the repo** and copy all files to the Pico's filesystem:
   ```bash
   git clone https://github.com/practice-together/pico-claw-micropython.git
   ```

3. **Configure** — Edit `config.py` with your Wi-Fi SSID/password, LLM API key, and desired system prompt.

4. **Deploy** — Upload the project files to the Pico using Thonny or `mpremote`:
   ```bash
   mpremote connect auto cp -r . :
   ```

5. **Run** — Unplug and re-plug the Pico W (or soft-reset). The agent will connect to Wi-Fi, initialize the display, and start its loop.

### Test Scripts

The repo includes incremental test scripts to verify each hardware component independently:

| Script | Tests |
|---|---|
| `test_lcd.py` | TFT display initialization and rendering |
| `test_step2.py` | Button and LED I/O |
| `test_step3.py` | Joystick ADC reading |
| `test_step5.py` | Wi-Fi connectivity and HTTP requests |
| `test_step7.py` | Full agent loop integration |

Run any test via Thonny or `mpremote run test_lcd.py`.

---

## Design Constraints & Trade-offs

Running an agentic framework on a microcontroller means working within hard limits:

| Constraint | Impact | Mitigation |
|---|---|---|
| 264 KB RAM | Can't hold large context windows or conversation history | Rolling window truncation, metadata-only skill injection |
| No threading | Agent loop is cooperative, blocking during LLM API calls | Async I/O via `uasyncio` where possible; visual "thinking" indicator |
| Wi-Fi only networking | Every LLM call has network latency + TLS overhead | Chunked streaming responses; aggressive prompt compression |
| Flash filesystem | Limited storage, no wear leveling guarantees | Minimal state persistence; skills loaded on-demand |
| No GPU/NPU | All inference is remote | The Pico is purely an orchestrator — it thinks via API |

This is by design. PicoClaw proves that the agentic pattern — sense, reason via LLM, act via tools — doesn't require a powerful host. The Pico W is a $6 orchestration node that bridges physical I/O with cloud intelligence.

---

## Relationship to OpenClaw

PicoClaw is not a port of OpenClaw. It's a ground-up MicroPython implementation inspired by the same architectural ideas:

| Concept | OpenClaw | PicoClaw |
|---|---|---|
| Runtime | Node.js on Linux/macOS | MicroPython on RP2040 |
| Channels | WhatsApp, Telegram, Discord, CLI | TFT touchscreen, joystick, buttons |
| Skills | JS/Python modules in `skills/` | MicroPython modules in `skills/` |
| Memory | Markdown files + hybrid search | Minimal rolling context window |
| Heartbeat | Autonomous time/event-driven loop | Cooperative polling loop |
| Model | Agnostic (Claude, GPT, DeepSeek, etc.) | Agnostic (any HTTP-compatible API) |
| Hardware | Desktop/server/Raspberry Pi | Raspberry Pi Pico W (RP2040) |

The key shared insight: an agent is just a loop that converts intent into tool calls. The host doesn't need to be powerful — it just needs to be able to call an API and act on the result.

---

## Project Structure

```
pico-claw-micropython/
├── boot.py              # Wi-Fi init, runs first on power-up
├── config.py            # Wi-Fi, API keys, pin mappings, system prompt
├── main.py              # Entry point — init hardware, start agent loop
├── framework/           # Core agent engine
│   ├── agent.py         # Agent loop (sense → think → act)
│   ├── llm.py           # LLM API client (HTTP/TLS)
│   ├── skills.py        # Skill discovery and registry
│   ├── display.py       # ST7796 TFT driver
│   ├── input.py         # Joystick, button, touch input manager
│   └── hardware.py      # LED, buzzer, RGB drivers
├── skills/              # Modular agent capabilities
│   ├── led_control.py
│   ├── buzzer_tone.py
│   ├── display_text.py
│   └── ...
├── test_lcd.py          # Hardware test: TFT display
├── test_step2.py        # Hardware test: buttons & LEDs
├── test_step3.py        # Hardware test: joystick
├── test_step5.py        # Hardware test: Wi-Fi & HTTP
└── test_step7.py        # Integration test: full agent loop
```

---

## Contributing

This is an experimental project exploring the lower bounds of agentic AI hardware. Contributions welcome — especially around memory optimization, new skills, and alternative display drivers.

---

## License

MIT

---

*Built with a Raspberry Pi Pico W, a touchscreen, and the conviction that agents don't need servers.*