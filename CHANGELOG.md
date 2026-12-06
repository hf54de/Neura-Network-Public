# Changelog

## Unreleased – 06.12.2026

### Development transfer

- Include the four application-view HTML export templates in the Rust source-control allowlist so the development transfer also contains the HTML, JavaScript and CSS required by the integrated exporter.

## Unreleased – 05.12.2026

### HTML exports

- Show the heading “Explore the Network: Project name” above the inputs in experiment HTML exports and use it in the browser title. Keep the localized experiment heading and append the project name without its directory or file extension. Escape the heading safely and retain array/list selection and calculation behavior.

## Unreleased – 04.12.2026

### HTML export filenames

- Use the training run numbers visible in history in new HTML clip filenames, including selected continuation ranges. Keep permanent run identities and continuation links unchanged; retain the run ID as a fallback for older histories without separate display numbers.

### Training protocol

- Make selected protocol rows distinctly dark blue with white text, retaining the same contrast when focus moves to an action button. Explicitly draw white expand/collapse chevrons for selected rows while preserving native arrows for unselected rows and the existing click behavior.
- Keep the protocol actions in one bottom row with short, single-line Delete and Apply labels and full tooltips. Highlight selected protocol rows across both columns and shorten the selection hint. Bound native widget, item-view, graphics-item and chart tooltips to their owning window, wrapping long text and paths while retaining their content.
- Add visible Delete protocol and Apply training parameters buttons below the protocol tree, retaining the context menu and confirmations. Enable deletion for one or more selected block headings and parameter import for exactly one block with parameters while training is stopped. Show import only when opened from the training window. Keep the existing window width with a separate action row and refresh button states after selection changes, rebuilding and deletion.
- Select multiple protocol block headings with Ctrl or Shift and delete them together from the context menu after one confirmation, with Cancel as the default and Escape action. Show the selected count and block details, preserve the selection on right-click and disable parameter import for multiple blocks. Persist the deletion in one atomic write and restore the entire batch on a write failure. Training runs and training data are retained.

## Unreleased – 03.12.2026

### Application-view HTML export

- Include an input slider above each exported network characteristic. Synchronize it with input cards, plot clicks, operating points, outputs and Reset inputs, using the existing input limits and decimal grid. Keep saved card dimensions and verify slider placement and interaction in the browser.
- Export the displayed application even when its saved layout contains a characteristic temporarily hidden by the tool because the network or mappings are incompatible. Apply the same visibility rules as the desktop view, retain the saved card and continue validating visible, supported characteristics. Cover the four-input FIB-4 project and preserve project files and live state.

### Project loading

- Keep the network canvas hidden until automatic Show All has fitted and centered the loaded project. Prevent the briefly enlarged intermediate view, including startup and consecutive project opens. Restore canvas visibility if loading fails or automatic fitting is cancelled by manual navigation.

## Unreleased – 02.12.2026

### Application-view HTML export

- Match the simplified HTML network view to the desktop card: small grayscale neuron dots, external input/output IDs, unlabeled hidden neurons, calibrated values and units with side bars, and a green ring/orange meter for the strongest output. Reserve separate space for labels and connections, honor value-visibility options and weight colors, and retain clickable calculation details. Check meter parity against the desktop implementation and the 3–8–1 layout in the browser.
- Integrate application-view HTML export into the author edition with a dedicated button, defaulting to the current project's `exporte` directory and offering to open the saved file. Export current unsaved layout, input values, in-memory images and learned weights through a detached network snapshot. Share the same module and bundled templates with the standalone launcher, include them in author builds only, and reject them in public release checks.
- Improve exported labels and instruments: fit short comments without splitting words, hide native number spinners, reserve room for values and units and stack narrow input headings when needed. Enlarge gauge scale labels with stronger contrast, show complete output names and a single value below the needle, and rename Initial values to Reset inputs (German: Eingaben zurücksetzen). Regenerate all examples and add a read-only copy of the chemical and hazardous-material storage project.
- Fit the complete exported application proportionally to the iframe or window on first load, on Show All and on viewport resizing, including enlargement above 100% or 200%. Center the fitted content and preserve manual zoom until Show All is selected again. Replace spaces in suggested and entered HTML filenames with hyphens, retaining directory names, and regenerate the example exports.
- Add a standalone exporter and launcher in `Anwenden-HTML-Export`, using saved project copies. Generate self-contained, interactive HTML with embedded backgrounds and graphic elements, input controls, output displays, input arrays with Clear, characteristics and simplified network views. Include German/English examples, browser checks and forward-calculation parity checks.

## Unreleased – 01.12.2026

### HTML exports

- Open the experiment window in array view when an input matrix is available. Preserve the selected array or list view as the HTML export's initial view, retaining the view switch and Clear button.
- Add a Clear button to the input array in the interactive experiment HTML export. Reset only the array's inputs, synchronize the array and list controls, and recalculate outputs once. Include German and English labels.

## Unreleased – 30.11.2026

### Windows builds

- Resolve the legacy EXE launcher's project directory from the BAT location and both PyInstaller entry scripts from their specification directory, supporting relocated source trees and paths containing spaces. Make the legacy project-translation build helpers derive their workspace from their script location.

## Unreleased – 26.11.2026

### Training and history

- Offer to renumber remaining runs by start date and time after confirmed deletion of one or more history runs, including deletion from the training window. Use Renumber and Cancel (German: Neu nummerieren / Abbruch), default and Escape to Cancel, and avoid a second numbering confirmation. Keep deletion when numbering is cancelled and omit the prompt when no runs remain. Preserve permanent identities, continuation links and active-run restoration.

## Unreleased – 25.11.2026

### Training and history

- Stabilize Time/Epoch only while the training pause is enabled: average up to 20 measured epoch durations, update at most four times per second and show the final average at the end. Reset smoothing when toggling the pause or starting a section. Keep ordinary timing and intentional-wait exclusion unchanged.
- Add personal, project-independent Training settings to reveal live network monitoring and demonstration controls, both hidden by default. Hidden monitoring is off. The optional 1–1,000 ms pause is adjustable during training and runs between complete epochs with responsive controls. Exclude actual intentional waits from training/epoch times, store them separately per run, show them in time tooltips and protocol results, and preserve them across continuation undo. Align the weight-selection button below the information button, retain the full-window height limit and update German/English help.
- Recognize repeated starting values across older and current history formats in the history table and reports. Compare weights, biases and topology by identity, account for known activation information, and accept missing legacy metadata without rewriting saved runs or changing training calculations.
- Confirm history renumbering before changing any run numbers. Default to Cancel, cancel on Escape or closing the prompt, and retain the unchanged history and selection when cancelled. Include German and English wording.
- Add optional history renumbering by run start date and time. Keep permanent internal IDs, active runs, continuation and starting-state links, learned values and undo checkpoints unchanged. Persist visible numbers and use them in training, comparisons, protocol views and future export labels; retain existing HTML filenames. Keep deleted protocol runs without a visible number and preserve their parameter import.
- Keep the training window's position, dimensions and chart area unchanged when switching between MSE, maximum individual error, network characteristic and weight trajectory, including their first display. Use shared stacked plot and toolbar areas and prevent long axis names from widening the window. Preserve full and compact view resizing and training calculations.
- Raise the relative improvement required to reset plateau monitoring from 0.1% to 1%. Retain the 1,000-epoch observation interval, smoothing, progress in either error metric and priority of the MSE target. The warning remains advisory and does not change training.
- Allow vertical resizing of the compact training view above its minimum height, giving the error chart the additional space while preserving readable controls and the existing width limits.
- Calculate the full and compact training windows' minimum width from their visible contents so training controls and full-view tools remain readable when narrowing the window. Preserve single-row controls and the existing height limits.
- Include the current project name in the training-history window title in German and English, using the existing new-project label for unsaved projects. Keep the window layout unchanged.
- Confirm changed optimizer, learning rate or applicable momentum before starting a linked continuation. Show previous and new values, default to Cancel and retain the option to restore the active run's parameters. Include German and English wording.
- Show imbalanced binary-target notes through the existing blinking status icon instead of a separate banner. Combine them with plateau notes in the yellow information dialog, stop blinking when read and preserve per-run dismissal without changing the window height. Include German and English labels.
- Show concrete old and new training-target values directly in protocol event rows, including epoch limits, target modes and error thresholds. Store new target changes as language-neutral values and render existing German/English details in the selected language without rewriting the journal. Keep expandable details, linked run blocks and deleted-run markers.
- Replace the new-run initialization checkbox and duplicate start buttons with three permanently visible, mutually exclusive start options: newly initialized values, the active run's original starting values, and the current learned state. Keep weights and bias visible and enable them only for new initialization. Use one New button, clearer training controls and revised German/English information dialogs; preserve legacy settings and independent continuation/target behavior. Compact row spacing and limit the full training window to 831 pixels including its frame.
- Restore the modified indicator after continuation undo by comparing with the saved project, including settings, input values, data, paths and metadata. Preserve unrelated edits and recheck after closing training without replacing the saved baseline.
- Replace the expanding inline plateau banner with a gently blinking yellow status icon in reserved space. Keep unread hints visible and blinking until clicked, even if learning resumes. Open the standard yellow information dialog on click, explain when progress has since resumed, and allow hiding the note for the run without resizing the training window.
- Detect plateaus after 1,000 epochs without meaningful progress in either error metric, using epoch-based smoothing independent of PC speed. Smooth isolated fluctuations, recognize accumulated small improvements, clear the warning when learning resumes, and restart observation on each training section. Confirm continuation undo with both epoch counts and Cancel as the default and Escape action.
- Add stepwise undo of same-parameter training continuations within a run. Restore weights, biases, optimizer and momentum state, curves, results and elapsed time, keep the original run protected, and persist remaining rollback boundaries in the project. Discard undone extensions and shorten the German and English training controls.
- Show average time per epoch when reopening or restoring a saved training run, calculated from its stored elapsed time and completed epoch count. Retain automatic seconds, milliseconds and microseconds formatting and show a dash when no epochs are available.
- Use the shared Rust batch evaluator for offline dataset metrics when preparing or restoring the training window. Keep live display calculations on their existing path, preserve error-detail selection and progress reporting, and retain the Python fallback.
- Report actual record-by-record progress while rechecking saved-run results, and service display events regularly during this calculation. Use the same progress reporting when reopening training or restoring a run after deletion, without changing the numerical calculations.
- Use a busy indicator for preparation stages without measurable progress and actual record counts for saved-result checks, instead of fixed stage percentages. Retain the current preparation message.
- Keep a shared preparation indicator visible while deleting a training run, restoring the remaining active run and rebuilding result curves. Hide it for the deletion confirmation and history selection, reuse it across nested calls, and remove it on completion, cancellation or failure.
- Show an immediate preparation progress dialog when opening the training window, covering network validation, training records, interface construction and saved-run restoration. Update progress during large record checks, prevent duplicate opening and remove the progress dialog on completion or failure. Include German and English messages.
- Display short epoch durations in milliseconds or microseconds so fast training runs show a readable time per epoch.
- Added a Rust backend for fast-mode training with Adam and SGD with Momentum. Live network updates continue to use Python.
- Added Adam alongside SGD with Momentum. Training history stores the optimizer state for resuming compatible runs, and the mathematics view shows how Adam updates weights and biases.
- Added training with the same initialization so different settings can be compared from the same starting weights and biases. Changed settings can also start a linked continuation run.
- Added optional recording of two selected weights over the course of training. The 2D weight trajectory can be reviewed in the training window, compared across compatible runs in the history, and included in analysis and reports.
- Added a network characteristic preview for compatible saved runs. The history can also display linked continuation runs on a shared epoch axis.
- Added resizable live chart windows and a shared chart background setting. The training history gives more space to the plot and keeps the run table compact.
- Added a project-specific training protocol for changes to the network, data, scaling, and training parameters. The protocol can display run details in a table and apply saved parameters to the training dialog.
- Preserved incompatible history entries for documentation when training data, scaling, neuron assignments, or activations change, while preventing incompatible runs from being restored or continued.

### Network, data, and analysis

- Automatically bundle visible connections in the layer-grid view, hiding individual lines and weight labels until a neuron is focused. Preserve the chosen detail-view connection mode through view switches and project settings, respect hidden connections, and explain the grid rule in German and English controls.
- Prevent repeated load-time Show All operations caused by scrollbar-driven viewport resizing. Refit only when the graphics view itself changes size and center once after deferred scrollbar layout, preserving delayed startup fitting and manual navigation. Cover scrollbar feedback and the digit-recognition grid in German and English with regression checks.
- Evaluate network characteristics in analysis, training-history previews, the training window and HTML clip samples through the shared read-only Rust batch engine, with a Python fallback. Preserve grid sizes, scaling, plot metadata and runtime/optimizer state. Reuse the analysis snapshot for its curve and operating-point marker, and refresh snapshots after changed weights or sampled training epochs. Verify curve parity, cancellation and clip replay with regression tests.
- Share read-only Rust dataset evaluation between the dataset comparison and result analysis. Preserve calibrated raw/internal errors, binary decisions and stable record ordering; reuse these results in error summaries, target-versus-actual plots and tolerance checks. Batch table repainting and preserve the legacy comparison window's final-record network display.
- Label the view-switch action with its destination: Grid View in the detailed network view and Network View in the grid view. Synchronize menu text, toolbar text and tooltip when switching or restoring display settings, in German and English.
- Accelerate the full influence analysis with a separate read-only Rust batch evaluator. Scale inputs once and reuse the unchanged baseline across input perturbations, retain all records and outputs, preserve runtime values and optimizer state, and keep a detached Python fallback when the native evaluator is unavailable. Include cancellation/progress updates, numerical regression tests and the analysis DLL in EXE builds and release-source checks.
- Keep the loaded-project overview fitted through delayed viewport size changes until the user deliberately zooms or pans. Compare automatic fitting with the manual Show All action and preserve subsequent manual navigation.
- Size compact layer frames to fit their headings in German and English, and center narrow neuron grids within the expanded frames.
- Defer the final Show All operation until the loading indicator is closed and viewport resizes have settled, including startup with a hidden main window. Skip repeated scene-bound scans while project objects are being created.
- Always run Show All after a project finishes loading, after revealing the viewport and applying its layout. Replace the saved zoom and delayed saved-center restoration with the complete-network overview in both detail and grid views.
- Add a compact layer-grid view for large networks, with neutral cells, neuron-type color strips and clickable headings to select an entire layer. Preserve detailed neuron positions when switching views and saving projects. Existing projects with at least 100 neurons initially use grids unless an explicit view preference has been saved.
- Apply rectangle selection once on mouse release instead of updating neuron selection while dragging. Preserve the previous selection until release, retain Ctrl to extend it, and allow dragging from the empty space within layer frames.
- Automatically use bundled display for visible networks with 2,000 or more connections. Disable the full individual-connection view in the context menu and settings, including loaded profiles and defaults, with an explanatory message.
- Allow the direct connections of a focused neuron to be inspected individually in bundled view. Limit weight-label collision checks to these visible connections and return to the bundled overview when the focus is cleared.
- Add a Clear button to the Explore array view and the application-view input matrix. Reset the matrix inputs to zero, synchronize their controls, and update the network output. Disable the application-view button in design mode.
- Keep the selection rectangle outline at a fixed screen-pixel width so it remains visible at very low editor zoom levels.
- Lower the editor zoom limit from 10% to 1% so large networks can be fitted into the window and selected in the overview.
- Fix slow network-structure rebuilds with bundled connections by skipping weight-label collision checks for hidden connections and batching UI-state updates.
- Show progress while removing the previous structure, creating hidden neurons, arranging layers, and rebuilding connections. Preserve connection-display settings and restore the previous network if the rebuild fails.
- Added interactive characteristic charts to the application view, with adjustable inputs, training points, and resizable chart windows. Improved the distinction between stored targets, interpolated targets, and predictions in the analysis view.
- Added a preview for automatic training-data scaling, including editable bounds, and a field for recording the origin of the training data.
- Added percentage deviations relative to the target or to the calibrated output range where applicable.
- Added progress feedback when opening projects and validation that rejects invalid network topology before loading it into the editor.
- Added display options to show, hide, or bundle network connections. Lowered the minimum zoom in the network overview from 20% to 10%.

### Project reports and HTML exports

- Redesigned HTML, PDF, and Word project reports with clearer sections, light-blue panels, and side-by-side charts where space permits. The HTML report places the full-width network diagram below the network summary.
- Added data origin, training-run details, weight trajectories, and classification results where available. Classification reports show how many cases the network classified correctly.
- Added separate public and author Windows builds. The build script lets the user choose the edition and writes either edition to the usual `dist/NeuronNet.exe` path. HTML exports are available in the author build.
- Added author HTML exports for project reports, training data tables, and the interactive Explore view. Training-data exports default to the project's training-data folder, and suggested filenames use hyphens in place of spaces.
- Added support for matrix controls and eligible network characteristics in Explore HTML. The characteristic slider stays aligned with the current point, and the transparent export can be embedded on a website.
- Added standalone HTML training clips for MSE, maximum individual error, recorded 2D weight trajectories, and network characteristics. The clip uses the chart and applicable scale selected in the training history, with configurable playback duration and end pause.
- Added colored labels and curve segments for linked runs. The clip displays the active run's training parameters alongside the results.
- Network-characteristic clips recompute the selected runs on a copy of the network at export time. A progress dialog shows the current run and epoch count and lets the user cancel before the file is written.
- Added an option to open the generated HTML in the browser after export.
- Aligned the headers of HTML training clips by removing the time-lapse and original-duration line.
- Added on-demand recomputation of missing 2D weight trajectories for HTML clips, with weight selection, progress, and cancellation.
- Use the Rust training engine when recomputing network characteristics and missing 2D weight trajectories for HTML training clips. Python remains available when the Rust DLL is unavailable.
- Use the same playback pace for all HTML training clips, with more time for the early epochs of each run.
- Allow HTML training clips embedded together on a website to share playback, pause, and restart controls.
- Renamed the application, exports, and Windows executable to NeuronNet. Existing settings and profiles remain compatible.

### Windows builds and GitHub

- Restore the README network diagram beside README.md and include Netzwerkstruktur.png in the private Rust transfer and Git allowlist so the embedded image is available in the repository.
- Accept multi-line commit descriptions in the private Rust GitHub transfer. Enter text line by line and finish with an empty line; cancel if no text was entered. Preserve line breaks and the existing transfer confirmation.
- Provide public source build instructions in `Programme/rust/BUILD.md`, including the Python dependencies and Rust toolchain needed to build the training DLL and Windows EXE. Keep the private `RUST-EXE-erstellen.bat` and `version_build.py` out of the public source archive.
- Package the German and English projects, tutorials, profiles, and `README.txt` from `Programme-Rust/dist` for Rust releases. Preserve `Netzwerkstruktur.png` in the public source archive.
- Added `RUST-EXE-erstellen.bat` to build public and author Windows releases with the embedded Rust training DLL. Its version prompt updates `Programme-Rust/VERSION.txt` and records version changes in the central changelog.
- Added `RUST-GitHub-Release-erstellen.bat` to verify the public EXE and publish the Windows package with Rust, MinGW and GCC license notices and the corresponding build source.
- Added `RUST-GitHub-Entwicklung-uebertragen.bat` for the private GitHub repository. Its first confirmed transfer removes the legacy `Programme` folder from the current branch while preserving the local files and earlier commits. Future transfers include `Programme-Rust` source and selected shared files.

### Examples and documentation

- Add a clickable https://neuronnet.de link beside the copyright in the German and English About dialog, opening the website in the default browser.
- Update the German and English public-edition manual texts in blue and add coloured screenshot notes and placeholders. Retain existing formatting, screenshots and page-break settings. Preserve contents links and restore English entry anchors without regenerating the tables of contents. Leave final review and screenshot replacement to the author.
- Add a separate conservative digit-recognition training dataset with 2,000 unique patterns, balanced at 200 per digit. Retain the 500 originals and add 1,500 small shifts or single-pixel stroke variants. Preserve each parent pattern's connected components, enclosed spaces, and bounding box; verify targets and cross-class separation.
- Add a separate synthetic training dataset for the 100-64-32-10 digit-recognition example with 5,000 unique patterns, balanced at 500 per digit. Include the 500 original patterns and controlled position, size, slant, stroke, and small-gap variants; validate one-hot targets and reject conflicting or overly similar cross-class additions.
- Add a separate German 10 x 10 digit-recognition example with a 100-32-10 network, one output per digit, 500 one-hot training patterns, and ten output displays. Preserve the original 100-32-4 project with its trained state and history.
- Updated the German and English example collections, including localized English project data and layouts.
- Updated the German and English integrated help and refreshed the packaged manuals. Added a web example for the three-zone temperature and process control project.

### Earlier unreleased changes

- Update the tested development runtime to Python 3.14.7 (64-bit), retaining PySide6 6.11.1 and PyInstaller 6.21.0. Document the environment in both README languages. The About dialog already reads the active Python runtime dynamically; existing executables retain their bundled runtime until rebuilt.

- Add optional automatic pruning to PLC exports (GX Works2, GX Works3 and IEC XML). The configurable absolute threshold defaults to 0.001; pruning is disabled by default. Omitted connections and weight constants affect only the export, and the preview shows the number removed. Nonzero thresholds may change model results.
- Confirm input/output structure changes before clearing training history; offer immediate training-data adjustment or cancellation. Preserve history for name-only changes. Add German and English warnings.

## 0.10.0-beta.08 – 16.11.2026

- Add a Rust training engine for Adam and SGD with momentum in fast mode, covering forward propagation, backpropagation, and updates to weights and biases
- Use Rust to recompute network characteristics and missing 2D weight trajectories for HTML training clips
- Embed the Rust training DLL in the public and author Windows builds
- Add a dedicated GitHub release script that verifies the public Rust build and includes third party license notices
- Add a dedicated private GitHub transfer script for the Rust source and preserve the previous Python version in Git history
- Document the Rust training engine and its dependencies in the English and German README
- Include Rust, MinGW, and GCC license notices in the Windows release package

## 0.10.0-beta.07 – 10.10.2026

- improve speed during training

## 0.10.0-beta.06 – 02.10.2026

- add live network characteristic plots to the training and analysis views
- add zooming, panning, point details, dataset navigation, and comparison controls
- improve training rollback, error handling, chart rendering, and window layouts
- validate network connections and warn when connections skip layers
- extend graphical experiments with new controls, gauges, scalable layouts,standard symbols, and grouped logic symbols
- update translations, automated tests, example projects, and documentation
- refresh the German and English manuals and packaged tutorial files

## 0.10.0-beta.05 – 16.09.2026

- add profile storage

## 0.10.0-beta.04 – 05.09.2026

- Add error curve for maximum single error.

## 0.10.0-beta.03 – 03.09.2026

- add SPS export

## 0.10.0-beta.02 – 02.09.2026

- Added an optional experimental PLC Export menu.
- Added export support for Mitsubishi GX Works2 and GX Works3.
- Generated editable local-label declarations and Structured Text from trained networks.
- Added separate copy functions for declarations and ST code.
- Added GX Works2- and GX Works3-specific declaration layouts.
- Added Excel-compatible clipboard data for GX Works3.
- Added target-specific EXP syntax for GX Works2 and GX Works3.
- Added support for analog and binary inputs and outputs.
- Added scaling constants, trained weights, and bias values to the generated declarations.
- Added syntax highlighting and editable export content.
- Added placeholders for future CODESYS, TwinCAT, and Siemens SCL exporters.
- Added an Experimental settings page for showing or hiding the PLC Export menu.
- Updated the German and English integrated help.

## 0.10.0-beta.01 – 31.08.2026

- Added a comprehensive project health check covering the network, training data, calibration, training status, and analysis availability.
- Unified information dialogs across the application with consistent yellow information panels.
- Added context-sensitive information buttons to major working windows and analysis tabs.
- Improved the Application View with clearer information about Explore and Edit modes.
- Added a structured and scrollable calculation path for selected neurons.
- Added the unscaled output value to the calculation path of scaled analog output neurons.
- Added a permanent Elements menu to the Application View.
- Added interactive element placement with a movable preview, grid snapping, and cancellation using Esc or right-click.
- Improved clipboard handling for graphic shapes, comments, and background images.
- Added Copy commands to the context menus of copyable elements and Paste to the context menu of an empty canvas area.
- Moved the canvas background color command to the Design menu.
- Disabled and greyed out all editing menus in Explore mode.
- Improved multi-selection performance by no longer selecting adjacent network connections automatically.
- Improved line endpoint handling when moving multiple selected elements.
- Updated the German and English help documentation and marked outdated screenshots for replacement.

## 0.9.0-beta.15 – 15.08.2026

- Application View and Training Improvements

## 0.9.0-beta.14 – 08.08.2026

- Improve graphical experiment editor and usability

## 0.9.0-beta.13 – 06.08.2026

- add grafic experiment

## 0.9.0-beta.12 – 05.08.2026

- network Improvements, Training Window Improvements, Bugfixes

## 0.9.0-beta.11 – 04.08.2026

- Improvements TEst and Analysis Windows, bug fixes

## 0.9.0-beta.10 – 02.08.2026

- Improvements and bug fixes

## 0.9.0-beta.9 – 01.08.2026

- create english version projects

## 0.9.0-beta.8 – 01.08.2026

- Fixing minor bugs; creating an intro window

## 0.9.0-beta.7 – 31.07.2026

- general improvement of the training window

## 0.9.0-beta.6 – 31.07.2026

- KI Assistant integration
- Designed the training target and training controls as aligned groups with
  unambiguous option buttons, clearer labels, and additional help texts
- Combined the evaluation functions in a single-row toolbar and renamed the
  previous loading command to "Training History"
- Expanded the introductory text of the Project Assistant to explain its
  purpose and expected results
- Prevented unwanted separate error-message windows when returning from the
  compact or minimized view to the full view
- Added a calm, optional splash screen with a NeuronNet graphic, tagline,
  version information, and actual loading messages; centered it over the saved
  main-window position and kept it visible for 2.5 seconds after loading
- Preserved the last saved network view when a startup project is opened
  automatically
- Prevented temporary messages and the permanent project summary from
  overlapping in the status bar
- Extended "File → New" with a common selection for an empty project,
  automatic network generation, creation from training data, and the Project
  Assistant

## 0.9.0-beta.5 – 29.07.2026

- Improve training guidance, history curves, and project usability
- Revised the project report with formatted descriptions, a clearer header, a
  combined training table and curve, and complete output evaluations
- Added a project-independent assistant for generating editable AI prompts for
  custom projects, network proposals, and training data
- Updated the project prompt to request unscaled raw data; added access to the
  experiment from the training window and corrected the initial save location
  for new projects

## 0.9.0-beta.4 – 28.07.2026

- Improve training workflow, history and error display

## 0.9.0-beta.3 – 27.07.2026

- Analysis window revised
- Revised the training window with a common target selection for new and
  continued runs
- Allowed stopped training runs to continue with the same training target
- Extended the training history with the maximum individual error and an
  appropriate initial width
- Made automatic network arrangement initially retain the existing spacing
- Improved the layout of the influence analysis and technical training data
- Prevented the project overview from opening automatically at program startup
- Removed the unnecessary "Show Project Workflow" switch from the menu

## 0.9.0-beta.2 – 26.07.2026

- Version control established

## 0.9.0-beta.1 – 26.07.2026

- First centrally versioned public beta release of NeuronNet.
