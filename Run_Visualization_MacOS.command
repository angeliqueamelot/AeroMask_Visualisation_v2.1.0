#!/bin/bash

# Force macOS to execute in the folder where the script actually lives
cd "$(dirname "$0")" || exit

echo "Running Aeromask Visualization..."

if ! command -v uv &> /dev/null; then
    echo ""
    echo "[Requirement Missing] The application requires 'uv' (a fast Python manager) to run."
    echo "You can read more about it here: https://docs.astral.sh/uv/getting-started/installation/"
    echo ""
    read -p "Would you like to install 'uv' automatically right now? [Y/n]: " choice

    case "$choice" in
        n|N )
            echo ""
            echo "Installation aborted. Please install 'uv' manually and run this launcher again."
            exit 1
            ;;
        * )
            echo ""
            echo "[Setup] Downloading and installing 'uv'..."
            curl -LsSf https://astral.sh/uv/install.sh | sh

            # Inject the new paths into the current session
            export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
            echo "[Setup] Installation complete!"
            echo ""
            ;;
    esac
fi

# Run the application
uv run src/main.py
