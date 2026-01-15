# Build from workspace root with: docker build -f sls_game_server/Dockerfile -t sls-game-server .
FROM ghcr.io/astral-sh/uv:python3.12-trixie

# Install Rust (needed for slay_the_spire_gym)
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
ENV PATH="/root/.cargo/bin:${PATH}"

RUN adduser agentbeats
USER agentbeats
WORKDIR /home/agentbeats/tutorial

# Copy package files as root first, then chown
USER root
COPY sls_game_server/pyproject.toml sls_game_server/README.md ./
COPY sls_game_server/src ./src
RUN chown -R agentbeats:agentbeats /home/agentbeats/tutorial

USER agentbeats

# Install dependencies and package in editable mode
RUN uv sync && uv pip install -e .

# Expose the default game server port
EXPOSE 9009

# Set entry point to run the game server
ENTRYPOINT ["uv", "run", "python", "-m", "sls_game_server.game_server"]
CMD ["--host", "0.0.0.0", "--port", "9009"]
