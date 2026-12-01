{
  description = "LLM-useful CLI tools and skills";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs =
    {
      self,
      nixpkgs,
    }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "aarch64-darwin"
      ];

      lib = nixpkgs.lib;

      eachSystem =
        f:
        lib.genAttrs systems (
          system:
          f {
            inherit system;
            pkgs = nixpkgs.legacyPackages.${system};
          }
        );

      treefmt = eachSystem ({ pkgs, ... }: pkgs.treefmt.withConfig ./nix/treefmt.nix);
    in
    {
      packages = eachSystem ({ pkgs, ... }: pkgs.callPackages ./nix/packages.nix { });

      checks = eachSystem (
        { system, ... }:
        import ./nix/checks.nix {
          inherit lib;
          packages = self.packages.${system};
          treefmtCheck = treefmt.${system}.check self;
        }
      );

      formatter = treefmt;

      homeModules = import ./nix/home-modules.nix { inherit self lib; } // {
        default = import ./nix/home-manager.nix;
      };
    };
}
