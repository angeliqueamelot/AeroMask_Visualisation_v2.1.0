# AeroMask Visualization (User Guide)

A scientific visualization and measurement tool for aerodynamic and acoustic data gathered with the AeroMask.

* Prototyped by **Angélique AMELOT**
* Developed in Python by **Aimeric LOUYS**

---

## 📑 Table of Contents

### For Researchers/End-Users

1. [Getting Started (Launch Instructions)](#1-getting-started-launch-instructions)
2. [Visualization: Loading & Configuring Data](#2-visualization-loading--configuring-data)
3. [Measure Tab: Plotting & Data Sync](#3-measure-tab-plotting--data-sync)
4. [Taking Measurements & Exporting](#4-taking-measurements--exporting)
5. [Customizing Preferences & Support](#5-customizing-preferences--support)

### For Developers/Maintainers

1. [Architecture Overview (MVC)](#1-architecture-overview-mvc)
2. [The Configuration Engine (TOML & JSON)](#2-the-configuration-engine-toml--json)
3. [Developer Setup & Dependencies](#3-developer-setup--dependencies)

---

## 🧑‍🔬 PART 1: User Guide (For Researchers/End-Users)

### 1. Getting Started (Launch Instructions)

* NOTE: This application uses a lightweight tool called `uv` to manage its environment autonomously. An Internet connection is **NECESSARY** when the app is launched for the first as Python needs to install what the app relies on (More info on the app's dependencies in the **Developers & Mainterners** section).

#### Launching on Windows

Open the extracted application folder and double-click the **`Run_AeroMask_Viewer.bat`** file.

#### Launching on macOS 
Place the folder AeroMask_Visualization_v2.0.0 at the root of your system (home).

Open your Terminal, navigate to the extracted folder, and grant execution permissions once by running `chmod +x Run_Visualization_MacOS.command`. It is necessary to authorize the Run_Visualization_MacOS.command file in System Settings under Privacy & Security
Mac users can then double-click the `.command` file. 

#### Launching on  Linux

Open your Terminal, navigate to the extracted folder, and grant execution permissions once by running `chmod +x  Run_AeroMask_Viewer.sh`. Linux users run the `.sh` file in the terminal.


#### First-Time Setup

Regardless of your operating system, the launcher will ask if you want to install `uv` the first time you run it. That should not happen if you have `uv` already installed. Type `Y` and press Enter. The app will launch immediately afterward.

---

### 2. Visualization: Loading & Configuring Data

The Visualization tab is your dynamic workspace. Changes made here (like zero-lines or calibration) affect the graphs instantly. If you unassign a channel, the graph reverts to its original raw state.

*Note: Except the menu at the top, the app won't respond until a .mat file is loaded.*

#### Loading Files

Use the Startup Dialog or the **File -> Open** menu. Loading a `.mat` file provides the core data. Loading a `.scl` applies calibration to aerodynamic channels.

#### Assigning Channels

Graphical controls in the Config panel are disabled until you assign a channel. Use the dropdowns to map the raw data to the **Microphone, IOP, NAF, OAF, or EGG**.

#### TextGrid Navigation

TextGrid UI options remain disabled until a `.TextGrid` file is actually loaded. Once loaded, you can check the "Display" box to overlay annotations on a graph. Clicking any row in the TextGrid list will instantly zoom the graph to that specific phonetic interval.

---

### 3. Measure Tab: Plotting & Data Sync

**CRITICAL CONCEPT:** The Measure tab is completely isolated from the Visualization tab to ensure high performance. It does not update automatically.

#### Importing Data (Plot Data)

The Measure tab imports exactly what is currently visible in the Visualization tab. If you zoom into a specific time range in Visualization, clicking the **"Plot Data"** button in the Measure tab will import only that zoomed snippet. If you load a new TextGrid, you must click "Plot Data" again to see it.

#### Data Protection Warnings

Because measurements rely on specific mathematical arrays, changing the source data will wipe your measurement table. The app will warn you and allow you to save your table first if you:

* Load a new `.mat` file.
* Change a channel assignment, calibration, or zero-line in Visualization.
* Apply an audio transformation in Visualization.
* Uncheck a currently plotted data source in the Measure tab.
*(Note: Safe actions, like checking a new channel box or loading a TextGrid, will not trigger a wipe).*

---

### 4. Taking Measurements & Exporting

#### Placing Measurement Lines

Left-click on the graph to place a vertical boundary line. Left-click again to place the second boundary line. The application will instantly calculate statistics (Duration, Max, Min, Mean) for that time range and add them to the table.

#### Canceling a Line

If you placed a single line by mistake, **Right-Click** anywhere on the graph to cancel and remove it.

#### Navigating the Table

* **Zoom:** Double-click the **Row Number** on the far left of the table to instantly zoom the graph to that measurement's exact time range.
* **Delete:** Select any cell in a row (or the entire row) and press the **Delete** or **Backspace** key on your keyboard to permanently remove that measurement.

#### Exporting Data (File -> Save As / Export As)

* **Microphone Channel as New .wav:** Extracts the currently visible time-range of the Microphone graph as a playable audio file.
* **Cut Zoomed Data:** Crops all active graphs to your current zoom level and saves them as a new `.mat` file.
* **Save Table:** Click the button beneath the measurement table to export your statistics and comments as a `.csv` file.

---

### 5. Customizing Preferences & Support

#### Discovering Features & Support

This manual covers the core concepts, but the application contains many features adapted from the original MATLAB prototype. We encourage you to explore the menus and settings! If you encounter issues, or wish to request the implementation of a missing MATLAB feature, or a completely new one, please contact the application maintainers.

#### App Preferences

You can customize the application's behaviors via the **Preferences** menu at the top of the screen:

* **Downsampling Method:** Change graph rendering density live (Subsample for speed, Peak for extremes, or Mean for smoothed averages).
* **Edit Preferences File...:** Opens the hidden `user_preferences.toml` file in your default text editor. Here you can permanently modify IOP constants, UI slider limits, line colors, and background themes. Save the file and restart the app for changes to take effect.
* **Open Preferences Folder...:** Instantly opens the hidden .aeromask folder on your computer where the `user_preferences.toml` file is stored.
* **Reset Preferences to Default:** If you accidentally break a setting or want to upgrade to a newer default layout, click this to safely wipe your custom `user_preferences.toml` file and restore the factory settings.

---

## 💻 PART 2: Developer Notes (For Developers/Maintainers)

### 1. Architecture Overview (MVC)

The application follows the **Model-View-Controller (MVC)** design pattern.

* **View (`main_window.py`, `graphs_widget.py`):** Pure UI layout. These files contain no or very few file I/O or core logic.
* **Controller (`main_controller.py`, `measure_controller.py`):** The brains. The controllers catch UI signals, execute transformations, and push updated data back to the Views.
* **Model (`data_model.py`):** Strictly typed memory structures using `pydantic` and `@dataclass`.

### 2. The Configuration Engine (TOML & JSON)

The application uses a dual-configuration architecture:

1. **Global User Preferences (`user_preferences.toml`):** Managed via `utils/config/user_preferences.py`. The app reads `~/.aeromask/user_preferences.toml` and parses it into strict Pydantic Models (`AppConfig`). Hardcoded "magic numbers" (colors, UI limits, etc.) are strictly forbidden in logic classes; they must be pulled from the `USER_PREFS` object. If a user introduces a typo in the TOML, Pydantic’s validation safely reverts to factory defaults.
2. **Workspace Configuration (`.Config` files):** These are **JSON-based** files generated via the UI. They serialize the user’s specific channel assignments, zero-line settings, and file paths to allow for easy session restoration.

### 3. Developer Setup & Dependencies

This project is managed by **Astral's `uv`**. To set up your environment:

1. **Install uv:** If not already installed, follow the [official installation guide](https://docs.astral.sh/uv/getting-started/installation/).
2. **Sync Project:** Run `uv sync` at the project root. This creates the virtual environment and installs all dependencies listed in `pyproject.toml`.
3. **Core Dependencies:**
   * **GUI & Plotting:** `PySide6` for the interface, `pyqtgraph` for real-time visualization.
   * **Data Handling:** `numpy` & `scipy` for calculation, `h5py` for MATLAB (.mat) file support.
   * **Validation:** `pydantic` & `numpydantic` to ensure data integrity during ingest.
   * **Audio & Phonetis:** `sounddevice` for playback and `praat-parselmouth` for advanced signal analysis.
4. **Tooling:** We utilize `ruff` for linting and `pyrefly` for static analysis.
5. **Deployment Tooling:** To publish releases directly to Koda from your terminal, this project uses the official GitLab CLI (`glab`). If you intend to publish updates, please follow the [official glab installation guide](https://gitlab.com/gitlab-org/cli) and authenticate your machine by running `glab auth login`.

Run `uv run src/main.py` or the proper system script (.sh, .bat, .command) to start the application.

### 4. Bundling & Distribution

Because the application is distributed as an open-science, hackable workspace, you must package the raw source code without bundling local virtual environments (`.venv`), cache files (`__pycache__`), or Git history.

This project includes a dedicated CLI tool to handle releases cleanly. Run these commands from within the active `uv` environment.

**Step 1: Build the Release**
To generate a clean, lightweight release zip that matches the project's current version, run:

```bash
python dev_tools/release.py build

*Note: This script reads pyproject.toml, extracts the current version, and outputs a perfectly named AeroMask_Visualization_v[VERSION].zip file directly into your project folder.*

**Step 2: Publish to GitLab**
Once the ZIP file is generated and verified, you can push it directly to the GitLab Releases page by running:

```bash
python dev_tools/release.py publish
```

*Note: This script requires the glab CLI to be installed and authenticated on your machine. It will automatically upload the .zip, create the Git tag, draft the release notes, and then clean up the local .zip file to keep your workspace pristine.*

That ZIP file is what the end user expects, and therefore must to get.
