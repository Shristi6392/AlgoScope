FROM gcc:14

RUN useradd --create-home --uid 10001 runner \
    && mkdir -p /workspace \
    && chown runner:runner /workspace

WORKDIR /workspace

USER runner

CMD ["g++", "--version"]
