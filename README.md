<p align="center"><img src="logo.png" width="128" alt="PinchZoom logo"></p>
<h1 align="center">PinchZoom</h1>
<p align="center">Pinch on your Mac trackpad to zoom in DaVinci Resolve.</p>

PinchZoom turns the trackpad pinch into a zoom for:

- the timeline
- the Fusion node editor
- the Color node editor

It is one Python script that runs inside DaVinci Resolve. There is no separate app and nothing in the menu bar.

<p align="center"><img src="screenshot.jpg" width="340" alt="PinchZoom settings window"></p>

## Requirements

- macOS and a trackpad
- DaVinci Resolve installed in `/Applications`

Tested on DaVinci Resolve Studio 21.2.2 and macOS 27.3.1. The free version of Resolve has not been tested.

## Install

1. Download **[PinchZoom-Setup.pkg](https://github.com/VaddaDev/pinchzoom-resolve/releases/latest/download/PinchZoom-Setup.pkg)** and open it.
2. The setup is not signed by an Apple developer account, so macOS blocks it the first time. Go to **System Settings > Privacy & Security**, scroll down and click **Open Anyway**.
3. Follow the steps in the setup.
4. In Resolve, choose **Workspace > Scripts > PinchZoom**.
5. The first time, PinchZoom shows a page with an **Open System Settings** button. Click it and turn on **DaVinci Resolve** in the list.

To install from the source instead, download this repository and run `bash install.sh` in its folder. `bash build-setup.sh` builds the setup file.

PinchZoom then starts together with Resolve. To zoom the timeline at the pointer instead of the playhead, turn on **View > Zoom Around Mouse Pointer** in Resolve.

## Settings

Choose **Workspace > Scripts > PinchZoom** to open the settings. Changes apply from the next pinch. Hover over an ⓘ to see what an option does.

## About the permission

macOS lists this permission under **System Settings > Privacy & Security**, as Accessibility or System & App Protection Override depending on the version. It belongs to DaVinci Resolve, so it also covers every other script and plug-in that Resolve runs. Only install the ones you trust. PinchZoom needs it to read the pinch and to send the matching scroll. It makes no internet connections.

## Known limits

- In Color, the pinch works where the node editor sits in the default layout. If you move or resize the panels, change `AREAS` in `PinchZoom.py`.
- Resolve limits how far Color nodes can zoom out. PinchZoom cannot go past that limit.
- PinchZoom reads trackpad events that Apple does not document. A macOS update could break it.

## Uninstall

Download this repository, run `bash uninstall.sh` in its folder, then quit Resolve.

## License

[MIT](LICENSE). PinchZoom is not affiliated with Blackmagic Design. DaVinci Resolve is a trademark of Blackmagic Design.
