FROM elixir:1.20.4-otp-29@sha256:c904ce753c35768c76a3be6f16428a83f8237ca0c402355b49bac99d74da2beb

ADD --checksum=sha256:bac08322ea3698157eb2373bb5b65e38c15df9dd41e1c06f142f874367fa472f https://github.com/elixir-lsp/elixir-ls/releases/download/v0.31.1/elixir-ls-v0.31.1.zip /tmp/elixir-ls.zip
RUN unzip -q /tmp/elixir-ls.zip -d /opt/elixir-ls \
    && rm /tmp/elixir-ls.zip \
    && chmod +x /opt/elixir-ls/*.sh \
    && MIX_ENV=prod elixir /opt/elixir-ls/quiet_install.exs

ENTRYPOINT ["/opt/elixir-ls/language_server.sh"]
