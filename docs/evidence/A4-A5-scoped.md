# Campaign A scoped verification observations

- A4 source 838bd70d0826d2b81b72a0b908aa4b2672f6e9bb, [run 48093318003](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48093318003), job 147572574557: installed wheel and pip check passed, 23 tests passed in 0.95s; artifact 16182386527, ZIP SHA-256 e01b22dd6cc0d84508785c7bfbd96d54ec4f805f54edd51b19a0fa11781aae87.
- A5 source f006ca75423f4c3624d8ba9f1617723127201a19, [run 48093680942](https://github.com/SaridakisStamatisChristos/AetherNotebook/actions/runs/48093680942), job 147573872607: installed wheel and pip check passed, 26 tests passed in 0.63s; artifact 16182494851, ZIP SHA-256 28ee6ee4348cc39c0fc8f30109169eb45cf1cd796b4946ad6d6043e44a172c29.
- Runner logs observed, artifact bodies not independently downloaded. These are scoped Ubuntu 3.12 observations, not F5 native qualification.
- A1 transitive version lock and offline runtime qualification still need final review. A2 aggregate limits and A4 full crash/symlink/backup edge coverage require adversarial review before package closure. A3 round-trip and inertness tests pass. A5 SDK/CLI digest parity, edit and invalid-request behavior pass.
