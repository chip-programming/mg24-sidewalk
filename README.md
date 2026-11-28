# BRD2703A Amazon Sidewalk BLE prototype

Target: EFR32MG24B210F1536IM48 on the BRD2703A xG24 Explorer Kit.

Firmware is built on GitHub Actions using Silicon Labs' official headless tools. Simplicity Studio and the SDK are not required on the Windows flashing computer. The initial workflow checks the available SDK packages before adding the board-specific generation and build steps.

This is an experimental BLE-only port. Compilation, on-board startup, registration, traffic, and power-cycle recovery are separate checks; none is implied by the others. No SX1262 or LR1110 is required for the BLE transport.

The public repository contains build configuration only. AWS credentials, per-device private keys, manufacturing data, and device registration state must remain local. They are not needed to compile the application.

References:

- [Silicon Labs SLT installation](https://docs.silabs.com/simplicity-installer-slt/latest/slt-cli/slt-getting-started-slt-cli-first-time-installation-setup)
- [Reproducible SLC build environment](https://docs.silabs.com/simplicity-slc/6.0.22/slc-common-workflows/create-a-reproducible-build-environment)
- [BRD2703A hardware](https://www.silabs.com/development-tools/wireless/efr32xg24-explorer-kit)
