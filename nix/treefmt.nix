{ pkgs, lib, ... }:
let
  # mypy checks whole packages, so the file list treefmt passes is ignored.
  mypy =
    dir:
    {
      modules ? [ "." ],
      extraPythonPackages ? [ ],
      options ? [ ],
    }:
    {
      command = pkgs.runtimeShell;
      options = [
        "-euc"
        ''
          cd ${dir}
          export PYTHONPATH=${pkgs.python3.pkgs.makePythonPath extraPythonPackages}
          exec mypy ${lib.escapeShellArgs (options ++ modules)}
        ''
      ];
      includes = [ "${dir}/*.py" ];
    };
in
{
  runtimeInputs = [
    pkgs.mypy
    pkgs.nixfmt
    pkgs.prettier
    pkgs.ruff
    pkgs.rustfmt
    pkgs.shellcheck
    pkgs.shfmt
  ];
  settings = {
    excludes = [ "package-lock.json" ];
    formatter = {
      mypy-calendar-cli = mypy "calendar-cli" {
        extraPythonPackages =
          let
            types-icalendar = pkgs.callPackage ../calendar-cli/types-icalendar.nix {
              python = pkgs.python3;
            };
          in
          with pkgs.python3.pkgs;
          [
            icalendar
            pytest
            types-icalendar
            types-python-dateutil
          ];
      };
      mypy-pexpect-cli = mypy "pexpect-cli" {
        extraPythonPackages = with pkgs.python3.pkgs; [
          pexpect
          pytest
        ];
      };
      mypy-gmaps-cli = mypy "gmaps-cli" {
        extraPythonPackages = [ pkgs.python3.pkgs.pytest ];
      };
      mypy-browser-cli = mypy "browser-cli" {
        extraPythonPackages = with pkgs.python3.pkgs; [
          pytest
          selenium
          websockets
        ];
      };
      mypy-context7-cli = mypy "context7-cli" { };
      mypy-screenshot-cli = mypy "screenshot-cli" {
        extraPythonPackages = [ pkgs.python3.pkgs.pytest ];
      };
      mypy-tasker-cli = mypy "tasker-cli" {
        extraPythonPackages = [ pkgs.python3.pkgs.pytest ];
      };
      mypy-kagi-search = mypy "kagi-search" {
        extraPythonPackages = with pkgs.python3.pkgs; [
          beautifulsoup4
          types-beautifulsoup4
        ];
      };
      mypy-weather-cli = mypy "weather-cli" { };
      nixfmt = {
        command = "nixfmt";
        includes = [ "*.nix" ];
      };
      prettier = {
        command = "prettier";
        options = [ "--write" ];
        includes = [
          "*.cjs"
          "*.css"
          "*.html"
          "*.js"
          "*.json"
          "*.json5"
          "*.jsx"
          "*.md"
          "*.mdx"
          "*.mjs"
          "*.scss"
          "*.ts"
          "*.tsx"
          "*.vue"
          "*.yaml"
          "*.yml"
        ];
      };
      ruff-check = {
        command = "ruff";
        options = [
          "check"
          "--fix"
        ];
        includes = [ "*.py" ];
      };
      ruff-format = {
        command = "ruff";
        options = [ "format" ];
        includes = [ "*.py" ];
      };
      rustfmt = {
        command = "rustfmt";
        options = [
          "--config"
          "skip_children=true"
          "--edition"
          "2024"
        ];
        includes = [ "*.rs" ];
      };
      shellcheck = {
        command = "shellcheck";
        includes = [
          "*.sh"
          "*.envrc"
        ];
      };
      shfmt = {
        command = "shfmt";
        options = [
          "-w"
          "-i"
          "2"
          "-s"
        ];
        includes = [
          "*.sh"
          "*.envrc"
        ];
      };
    };
  };
}
