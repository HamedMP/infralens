"""Interactive setup wizard for Infralens."""

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    Label,
    Static,
)
from textual.screen import Screen

from infralens.config import PROVIDERS, get_configured_providers, save_env


class WelcomeScreen(Screen):
    """Welcome screen with provider selection."""

    CSS = """
    WelcomeScreen {
        background: #1e1e1e;
    }

    .welcome-title {
        text-align: center;
        color: #cc7755;
        text-style: bold;
        margin: 2 0 1 0;
    }

    .welcome-subtitle {
        text-align: center;
        color: #808080;
        margin-bottom: 2;
    }

    .provider-list {
        width: 60;
        margin: 0 auto;
        padding: 1 2;
        background: #2d2d2d;
        border: solid #3d3d3d;
    }

    .provider-item {
        height: auto;
        margin: 0 0 1 0;
    }

    .provider-status {
        color: #6a9955;
        margin-left: 2;
    }

    .provider-missing {
        color: #808080;
        margin-left: 2;
    }

    .button-row {
        margin-top: 2;
        width: 60;
        margin-left: auto;
        margin-right: auto;
    }

    Button {
        margin: 0 1;
    }

    .primary-button {
        background: #a65d40;
    }
    """

    BINDINGS = [
        Binding("enter", "continue", "Continue"),
        Binding("escape", "quit", "Quit"),
    ]

    def __init__(self):
        super().__init__()
        self.selected_providers: set[str] = set()

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll():
            yield Label("Infralens Setup", classes="welcome-title")
            yield Label("Select the cloud providers you want to configure", classes="welcome-subtitle")

            configured = get_configured_providers()

            with Vertical(classes="provider-list"):
                for provider_id, provider in PROVIDERS.items():
                    is_configured = configured.get(provider_id, False)
                    with Horizontal(classes="provider-item"):
                        checkbox = Checkbox(provider.name, id=f"check-{provider_id}")
                        if is_configured:
                            checkbox.value = True
                            self.selected_providers.add(provider_id)
                        yield checkbox
                        if is_configured:
                            yield Label("[configured]", classes="provider-status")
                        elif not provider.env_vars:
                            yield Label("[CLI auth]", classes="provider-missing")

            with Horizontal(classes="button-row"):
                yield Button("Continue", variant="primary", id="continue", classes="primary-button")
                yield Button("Skip Setup", id="skip")
        yield Footer()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        provider_id = event.checkbox.id.replace("check-", "")
        if event.value:
            self.selected_providers.add(provider_id)
        else:
            self.selected_providers.discard(provider_id)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "continue":
            self.action_continue()
        elif event.button.id == "skip":
            self.app.exit()

    def action_continue(self) -> None:
        # Filter to only providers that need API keys
        to_configure = [
            p for p in self.selected_providers
            if PROVIDERS[p].env_vars
        ]
        if to_configure:
            self.app.push_screen(ProviderSetupScreen(to_configure))
        else:
            self.app.push_screen(CompleteScreen())

    def action_quit(self) -> None:
        self.app.exit()


class ProviderSetupScreen(Screen):
    """Screen for configuring a single provider."""

    CSS = """
    ProviderSetupScreen {
        background: #1e1e1e;
    }

    .setup-container {
        width: 70;
        margin: 2 auto;
        padding: 2;
        background: #2d2d2d;
        border: solid #3d3d3d;
    }

    .provider-title {
        color: #cc7755;
        text-style: bold;
        margin-bottom: 1;
    }

    .step-label {
        color: #d4d4d4;
        margin: 0 0 0 2;
    }

    .guide-url {
        color: #569cd6;
        margin: 1 0;
    }

    .input-label {
        color: #808080;
        margin-top: 1;
    }

    Input {
        margin: 0 0 1 0;
    }

    .button-row {
        margin-top: 2;
    }

    .progress {
        color: #808080;
        text-align: right;
        margin-bottom: 1;
    }
    """

    BINDINGS = [
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, providers: list[str]):
        super().__init__()
        self.providers = providers
        self.current_index = 0
        self.collected_values: dict[str, str] = {}

    @property
    def current_provider(self):
        return PROVIDERS[self.providers[self.current_index]]

    @property
    def current_provider_id(self):
        return self.providers[self.current_index]

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll():
            yield Label(
                f"Provider {self.current_index + 1} of {len(self.providers)}",
                classes="progress",
                id="progress"
            )

            with Vertical(classes="setup-container", id="setup-container"):
                yield from self._provider_content()

            with Horizontal(classes="button-row"):
                yield Button("Back", id="back")
                yield Button("Next", variant="primary", id="next")
        yield Footer()

    def _provider_content(self) -> ComposeResult:
        provider = self.current_provider
        yield Label(f"Configure {provider.name}", classes="provider-title")

        yield Label("Steps:", classes="input-label")
        for i, step in enumerate(provider.guide_steps, 1):
            yield Label(f"{i}. {step}", classes="step-label")

        if provider.guide_url:
            yield Label(f"URL: {provider.guide_url}", classes="guide-url")

        for var in provider.env_vars:
            yield Label(var, classes="input-label")
            yield Input(
                placeholder=f"Paste your {var} here",
                password="SECRET" in var or "KEY" in var,
                id=f"input-{var}",
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "next":
            self._save_current()
            self._next_provider()
        elif event.button.id == "back":
            self.action_back()

    def _save_current(self) -> None:
        provider = self.current_provider
        for var in provider.env_vars:
            input_widget = self.query_one(f"#input-{var}", Input)
            if input_widget.value:
                self.collected_values[var] = input_widget.value

    def _next_provider(self) -> None:
        self.current_index += 1
        if self.current_index >= len(self.providers):
            # All done - save and show complete screen
            if self.collected_values:
                save_env(self.collected_values)
            self.app.push_screen(CompleteScreen())
        else:
            # Update screen for next provider
            self._refresh_content()

    def _refresh_content(self) -> None:
        # Update progress
        progress = self.query_one("#progress", Label)
        progress.update(f"Provider {self.current_index + 1} of {len(self.providers)}")

        # Clear and rebuild container
        container = self.query_one("#setup-container", Vertical)
        container.remove_children()
        for widget in self._provider_content():
            container.mount(widget)

    def action_back(self) -> None:
        if self.current_index > 0:
            self.current_index -= 1
            self._refresh_content()
        else:
            self.app.pop_screen()


class CompleteScreen(Screen):
    """Setup complete screen."""

    CSS = """
    CompleteScreen {
        background: #1e1e1e;
        align: center middle;
    }

    .complete-box {
        width: 50;
        padding: 2;
        background: #2d2d2d;
        border: solid #3d3d3d;
    }

    .complete-title {
        color: #6a9955;
        text-style: bold;
        text-align: center;
        margin-bottom: 1;
    }

    .complete-message {
        color: #d4d4d4;
        text-align: center;
        margin-bottom: 2;
    }

    .complete-hint {
        color: #808080;
        text-align: center;
        margin-bottom: 2;
    }

    Button {
        margin: 0 auto;
    }
    """

    BINDINGS = [
        Binding("enter", "launch", "Launch"),
        Binding("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(classes="complete-box"):
            yield Label("Setup Complete!", classes="complete-title")
            yield Label("Your credentials have been saved.", classes="complete-message")
            yield Label("Run 'infralens fetch' to pull data from your providers.", classes="complete-hint")
            yield Button("Launch Infralens", variant="primary", id="launch")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "launch":
            self.action_launch()

    def action_launch(self) -> None:
        self.app.exit(result="launch")

    def action_quit(self) -> None:
        self.app.exit()


class SetupApp(App):
    """Setup wizard application."""

    CSS = """
    * {
        scrollbar-color: #a65d40;
        scrollbar-background: #2d2d2d;
    }
    """

    TITLE = "Infralens Setup"

    def on_mount(self) -> None:
        self.push_screen(WelcomeScreen())

    def on_exit(self, result=None) -> None:
        if result == "launch":
            # Launch main app after setup
            from infralens.app import InfralensApp
            app = InfralensApp()
            app.run()
