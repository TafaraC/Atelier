# Atelier

Run **Launch Atelier.cmd** for the illustrated notebook or **Launch Studio.cmd** for the genre-neutral studio with sidebar navigation. The equivalent commands are `python -m atelier` and `python -m atelier --studio`. Both open the same local projects.

On Windows, the launchers open a dedicated Atelier window using Edge or Chrome app mode. Closing that window stops its local host. If neither browser is installed, Atelier opens in your default browser. Use `python -m atelier --browser` (optionally with `--studio`) to choose a regular browser tab. In tab mode, choose **Actions → Close local app** to stop the host. Both designs start on **Projects**. Choose an existing project, select **New project**, or open the optional **Ashwood example**. Use **Projects** to return to the list.

The notebook uses facing parchment pages and bound chapter tabs. Studio uses a navy workspace with illustrated chapter cards. The design switch in the navigation keeps your place. Both interfaces use the existing SQLite database, portable project archives and collaboration service. The original Windows frontend is available with `python -m atelier --native` or `python -m atelier --studio --native`.

Projects use stable record IDs. A 2D layout stores planar coordinates and a 3D blockout uses a right-handed, Y-up coordinate system. Images are keyed by SHA-256. Portable project archives contain a versioned project.json and an assets directory.


## Custom maps

Open a 2D level and choose **Import map**. The browser decodes the image and stores a PNG in the project. Replacing a map preserves its centre and world width. Use the drawing tool selector to place objects on a visible unlocked layer, and **Actions → Undo** to reverse a change.

[Archival artwork credits](docs/artwork-credits.md)
