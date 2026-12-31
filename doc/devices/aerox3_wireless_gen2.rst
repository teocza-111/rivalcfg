SteelSeries Aerox 3 Wireless Gen 2
==================================


Supported Models
----------------

.. rivalcfg_device_family:: aerox3_wireless_gen2_wired
.. rivalcfg_device_family:: aerox3_wireless_gen2_wireless


.. NOTE::

   The support of this mouse is based on third-party protocol documentation.
   The sensitivity has been tested on a real device in both wired and 2.4 GHz
   modes, the battery level and the color command in 2.4 GHz mode. The polling
   rate and the buttons mapping have not been confirmed on a real device yet.


Missing Features
----------------

The following feature are currently not supported by Rivalcfg:

* Choice of the effect played by the mouse itself
* Lift-off distance (reset to low when setting the sensitivity)
* Powering settings (high efficiency mode, sleep timer)
* Angle snapping, mouse rotation, acceleration and scroll jump
* Bluetooth mode
* Firmware version


Command-Line Usage
------------------

.. rivalcfg_device_cli:: aerox3_wireless_gen2_wired


Sensitivity (DPI)
-----------------

This mouse supports up to 5 sensitivity presets. You can set different DPIs on X and Y axis. You can define them like this:

::

    rivalcfg --sensitivity 800       # 1 preset (x=800dpi:y=800dpi)
    rivalcfg --sensitivity 800,1600  # 2 presets
    rivalcfg --sensitivity 800:1000,1600:1800  # 2 presets ;
    #                      ↑x1 ↑y1  ↑x2  ↑y2   # x1=800dpi  : y1=1000dpi,
                                               # x2=1600dpi : y2=1800dpi

You can switch preset using the button under the mouse wheel.

.. NOTE::

   When you set the sensitivity through the CLI, the selected preset always
   back to the first one.


.. NOTE:: From Python API, you can pass an ``int``, a ``tuple`` or a ``list``
   as parameter. You are also able to change the currently selected preset::

      mouse.sensitivity(800)
      mouse.sensitivity("800, 1600")
      mouse.sensitivity([800, 1600])
      mouse.sensitivity([
          [800, 1000],   # preset1 -> x1=800dpi,  y1=1000dpi
          [1600, 1800],  # preset2 -> x2=1600dpi, y2=1800dpi
      ])
      # select the second preset (1600 dpi)
      mouse.sensitivity([800, 1600, 2000, 4000], selected_preset=1)


Polling Rate
------------

The mouse stores one polling rate for the 2.4 GHz mode and an other one for the
wired mode. Rivalcfg sets both at once. The wired mode is limited to 1000 Hz, so
selecting 2000 Hz or 4000 Hz sets the wired mode to 1000 Hz.


Colors
------

This mouse supports colors. Various formats are supported.

.. include:: ./_colors.rst

.. NOTE::

   The colors are not saved in the onboard memory: the mouse goes back to its
   rainbow effect when it is turned off and on again.


Saving the Battery
------------------

The mouse can dim its LEDs or turn them off by itself. These settings apply to
its built-in rainbow effect::

    rivalcfg --led-brightness 5       # From 0 to 15
    rivalcfg --smart-lighting on      # LEDs are off while the mouse is moving
    rivalcfg --idle-brightness 0      # LEDs are off when the mouse is not used...
    rivalcfg --dim-timer 10           # ...for 10 seconds


Lighting Editor and Animations
------------------------------

The ``rivalcfg-lighting`` command opens an editor in your web browser to choose
the colors and an effect: static, breathing, blink, color wave, rainbow wave,
rainbow cycle or off.

::

    rivalcfg-lighting                       # Open the editor
    rivalcfg-lighting --install-autostart   # Run in background at login (Linux)
    rivalcfg-lighting --remove-autostart

Animations are computed by the computer and sent continuously to the mouse, so
the program must keep running. It also restores the colors when the mouse is
turned off and on. The editor is only reachable from your computer.

.. NOTE::

   Playing animations in 2.4 GHz mode can drain the battery within hours. By
   default the lights are turned off in this mode and the effect is only played
   when the mouse is wired. This can be changed in the editor.

.. NOTE::

   While it is running, ``rivalcfg-lighting`` replaces the colors set with the
   ``rivalcfg`` command.


Buttons
-------

.. figure:: ./images/aerox_3_buttons.svg
   :alt: Aerox 3 buttons schema

.. include:: ./_buttons.rst


Python API
----------

TODO
