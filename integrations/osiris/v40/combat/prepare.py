"""Build an isolated Osiris V40 practice server from pinned Lightkeeper sources."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = "89713ed4c9ac79c00bde8b266a0b4f3935de156f"
# All source hashes normalize CRLF checkouts to LF.
EXPECTED = {
    "abilities.py": "b89ca35bc16a9f2d28aa1f6bd1966622ef7e7fb953724bad25a1b8894e1c004e",
    "artifacts.py": "7c834fac97ae3162d126fee003e6acd15769adcbceb181134557fb681fbc2aab",
    "bounties.py": "35af963098238e133d006a08cb0608c212e6ea72bd18246e9daa343c7f1e7d07",
    "characters.py": "4d7bb1747033a93cebf80c7965d14728a9ff09ef538376ae4c428d2867c2bce5",
    "combat.py": "795997f7c0a456e7351b02d1cb671b824c8f2b1400aaa7b0079621e782174a4b",
    "conditions.py": "8f65b5ecdf71a579213e318da918ac72a67eb872bed9189823deaf09c16fce99",
    "draws.py": "6946df0101ac77056e08362cbdbc08dc63ae9b93d8ab3b9fe2f0477de14d3efb",
    "drserver.py": "23972d20c66cfd3a1224d9f866b41dfc954b7ed7cc27088fc9a7670421e080a6",
    "enemies.py": "af195aebb3035c1fa80a7bbbe156988660d96ec9bf36fb51cf79a5fb290f3952",
    "fishing.py": "a960df69eea9a5cb51166c1db938752841b1588e49af7ad28bea936c03c8d0f9",
    "football.py": "96ceb194cf84b1e61ca8da149cfdf0b1f836d30b896670eb9d9af44bb74f7238",
    "gate.py": "4b089b3e50a5efa2b6a78fd5a4389902c89a1fdf05b66e48b160e4f45a532e0c",
    "ground.py": "5fef48bbde9084fb848444e90c5b7f9c7b07d50646c5c35d07b67cf57f91ae08",
    "handbook.py": "b0bce010ca3c89022258eed40af95abba2fa261bf617ccb2e7b53d033356189e",
    "haven.py": "d95012e722e80245e36f9d5eaf99ad74c323a36cbf3d889a6683b7f84d697ee8",
    "missions.py": "2a473eedfc2797896f5f5fb59d95aca99de4e14e613802de698c2b613455ee32",
    "mpack.py": "9ecc060600d458e1d5dd0fe5f5896627fd2d97ad0c45694b09174226e0b8c27a",
    "platforms.py": "92fea4504aa83b2908592a5268f4179df7485c311b014d393b145ed2e3c673fb",
    "prologue.py": "6f77bdada95da402a8b431912159b41bdf983a970e2526f03a725e41d25d96da",
    "quests.py": "56cc9a77a2358e3c5a8554cdf6b38808c42df2feb860d9787a662ed7b6c05463",
    "races.py": "63683bfc44efdc3400debb10a5731cf667987289ca068edfab4cc117d447d358",
    "relics.py": "4909eb47ea5a38382fd464a8e7f789d3d84c0feea89e3970aadb557e2fab30d8",
    "rewards.py": "fb58bd93e82e796296696acd4aeb0c269179f3245e238e33207142a0c0461315",
    "shops.py": "e1f02b48f547f2591224932aae6afe48e2d487e530cdfd69720046b01d096dc6",
    "sparrow.py": "ffca3e42fb36eef1cea9a44c812efb7c9570768babac6301637c4f9abccc88d0",
    "steps.py": "e11feb1be037c2aad31b445261c6c18dc6c386fd613a0769ea0ffd938ccb3349",
    "strikes.py": "3c8bf62d1359ab32c20b376ee8b33eb53d95b75d00d349df16b4d062a81de639",
    "unsheathed.py": "774ef7d47ac99b46298073ce34b34d622cb461b32e789b54f7b7a6dcbc748fcb",
    "weaponry.py": "bc3a7048e8a5a309671c127fe193c1d4c5b162eafe42b5cbc948d0db2e3a75a9"
}
PATCHED = {
    "abilities.py": "0d2819f9f21475f43a0be33d7d8c3e6517f8e26586f558bd00af130199023c23",
    "artifacts.py": "b4f4b0b1030eb2dc5be0c3877f7cd699873e97309c461cb96f50766ac9eb0215",
    "characters.py": "8c439bc0b8e976a5eee7d8ab391cd15ac29607c1f80d4066a031f682240bddab",
    "combat.py": "2658bc4e34adcb6c6c766f4568580f86560e35c573201c79b6a95890b401be4d",
    "draws.py": "bd3ba6c2423188ff459c87a915f96ba4f3cd6808deb6f4a4ce8f34303715de79",
    "drserver.py": "b102198826cd688383891c61c99e50d42b0feb27d98970b1c4c3151c5d129052",
    "enemies.py": "8c38f6c574a4fb5e9e9d004fc2aecd4babbd37e8bb094dddbcebcd10dcb67b42",
    "gate.py": "dd4279fb08d739c0fdd6683095267c0c44c120d0907b6caaad5eeaa75358a2f0",
    "prologue.py": "53771c3bef4da9d83f9d669ec963cb7b8ba46176a4acfebdaa88d1fd2a15fd8b",
    "relics.py": "de2571b23cad8631111cbae330d5ffdd42ff7849ed0fb614636779a0e4f0ac6e",
    "rewards.py": "7b4a581d39dd9d36f62181f4102e29e94f26bd2c16363e7fc6eef80c1b36b4f9",
    "sparrow.py": "180a2cfec2860732431907a762efd274c77c4df5d38cd905fab6eff4d0ec670e",
    "strikes.py": "eb447fc5d698281c4a25cfed36c054061080dfa1c19c25f94c6efe9ea159e32e"
}
MODULES = {
    "arena21.py": "6329e07bec9d3ffc13b1801e9edb383cff55f8df933b28a86b446c01cf29033d",
    "astral25.py": "5e9135c61dfc31268cf0c6902429bb66084c80296d9b1bce3e9727dcf18cf26c",
    "body16_display.py": "5a964505fb26099f59704cb10bd76b7d5b322617c714c0690e0f21aef4a5b25f",
    "cap23.py": "dbfdc3db19804ee1e7fe83b2e5394015a7e0a87944ce8d3bb6c61a25dc832737",
    "cn113.py": "90d1661ab2aa265b35075564be8d521906cb2a47427f992952c4fa5b23649b9c",
    "cn_range.py": "1005bfe3cdc14a0a9c7477cf12c71ce5b1c54dc41b924a8c7134fe01d2e17827",
    "dawn23.py": "425b3bbe3b14fc23fe3d60408013dec5b3894e172bdc3e772750b3bce3536648",
    "draw113_36.py": "1b715c8e45d24fb7df0c83f9530715753c2c523873dbd836de54398592329fd2",
    "echo40.py": "e4de2203d689f72184c235b0244326c17ba20d6d21d5ceb724ca35648524b255",
    "echo_input40.py": "56b2dd5a498d1b54e680227bfba758316441c24afa289d88b343061aaccc49cf",
    "energy29.py": "e3d754b75baa52d6784fed172465210816a42ff52a689e2cc310b8606b4d3123",
    "enhanced27.py": "1da8b5ad999b3c5e752ece183bd645f782c0426037f9ed787446c6d001b8d403",
    "eye27.py": "1576328e33e61c40a6bbd2a28bfb6150da5b96b2222be524f85a79debf04a8d2",
    "eye_input29.py": "4414d41304738fb336b4840d8a09d5cb296d40318fa2a8e21827e5402a4d2a71",
    "flare23.py": "865fa930e58f6143d825abe1f76ecf4c7400f8a8d1888057ff913f202f4510a1",
    "gesture_feed20.py": "8f4c0dd461dc62dbd393b713791866fac78d7c9204b2785bd3841c6b98ad8392",
    "growth.py": "29096e250dfa995ec161a8fa3263dd86af145c6ad753e2a0e1456466b7098415",
    "guneye27.py": "1d54d6d1b10b44a56756100a258aceba581ac6db5ab31d2e5c5103e0cb9a15be",
    "h113_values.py": "3c85275f1c5e027dc9d05252829b6aadaaa27468331b1e6ad542a07b54eb3319",
    "hold27.py": "e33b3029889dc118481f15e8dc06494a97efe145bfa1adc689a342f343631b6c",
    "hud_rows22.py": "3db7b31d56ac290135bdf76abe43d6c74a591587cc0f48b6de9b5a6b7d66a88f",
    "identity20.py": "7fe8b97cc865ec86e57954089c5c94d0fe73e8fe5e9918cae5d85e2956e84561",
    "kit20.py": "eb882a7e3a969cf003ee56fb30803cd27192adce115024de61c237d382ab73bd",
    "light23.py": "dabe4c82aab6d6a8786d386f819af3e25375c5e4d27326e1cde2da2156a47384",
    "look36.py": "e3082d82cdc6839b614c4a7355880ef0c6cdabc0a6974c64100667d7a3995cee",
    "motion40.py": "26f759236dd197aeb2377510a7698cb54ab901606bb65a3e846e3c5a2445b796",
    "native_text15.py": "55437d93ace6e7fe4f6312cab35a174a3c5a284b3ddd75d0a30386cfeb26c125",
    "osiris.py": "facb76214fa95d12cb08fdaeddce8e0ba78086ff6251615a1772bd2e5b9e6e20",
    "osiris_effects.py": "a2c73996f35f79cb002fe6fae02e6bc750fec6ebf5b1bfcb767b566a878ed38e",
    "osiris_native.py": "2621c5e86f98776b45deb2098a2cf31ea3e30fb354d577033021cfd533be5758",
    "panel10.py": "dc1ac11449b94743a5cef97600fb2732172022d0bd0ce8445a432773d50d4b19",
    "phoenix_radius.py": "8221ae967a8697f2036f450a494408f49a2db90e0c28295bda9f7ae4a9636582",
    "portrait36.py": "be97534ec57ac0f7bff5062c8adfb78b2f37ea8c2e6c82f47e8a89be8751dc9e",
    "relic35.py": "43ac72bae3fa10b12c552575f0b22e5b4a7c343078f666f2820706cd23d67b0d",
    "ring27.py": "cbec0a58b8cbae4bc5dae385c3f15d2cafc508b692c21dcf7ef8416493105cc3",
    "roster18.py": "61e30d30415a6818b490c4b4ea703c5196c8e4c33745025cad08dd0a2b4e02c1",
    "route_feed28.py": "9e21531963657c1d4a137fe04b87905c50cf379ec028d9ac56ecdb363fc67786",
    "solar22.py": "327cd7a7fce5253248fe033dabdf7a3894a024bd90d4b8716519202e98f54593",
    "status22.py": "5d793b5293a31b0410f359bb1564764d23b84cfcac4d675370c4eba3576ec8bd",
    "summons.py": "3db3ef5ea0aa57e1fce1183bdd47b626d87af1a908eadf4d1986b54169d1a0fd",
    "talents38.py": "2b454925fe6f545cd20e2035634ccff9a11d5ea3d2409fcf604fbcc7986ddc47",
    "tan_flow.py": "8d1bcdc4c5755b8ca2a9e78ff581b8200b34de96277407a913eab31b7c4b7281",
    "training.py": "d0fa1958695cbd8a3da0e23b11e47092734bef8afea227c853a12c7a04a489ea",
    "wing20.py": "a483c2f140759c1ebc5851344797183f788d9548b51bffa2f3fb902b8eecf734"
}


def checked(path, expected):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file at {path}")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected {path}. Use the matching lab and clean server at {BASE}")
    return raw


def assemble(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(os.path.abspath(destination))
    if destination.name != "play_avatar16":
        raise ValueError("The V40 profile guard requires an output directory named play_avatar16")
    if destination.resolve() != destination or destination.is_relative_to(source):
        raise ValueError("Choose a separate directory outside the server, without links")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Use a new directory for this profile. Found {destination}")
    original = {name: checked(source / name, digest) for name, digest in EXPECTED.items()}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        root = Path(temp).resolve()
        server = root / "server_hand23"
        server.mkdir()
        for name, data in original.items():
            (server / name).write_bytes(data)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
        patch = (HERE / "integration.patch").read_bytes().replace(b"\r\n", b"\n")
        for flags in (["--check"], []):
            subprocess.run(["git", "apply", "--no-index", *flags, "-"], cwd=root,
                           env=env, input=patch, check=True)
        for name, digest in MODULES.items():
            (server / name).write_bytes(checked(HERE / "server" / name, digest))
        expected = {**EXPECTED, **PATCHED, **MODULES}
        if {path.name for path in server.iterdir()} != set(expected):
            raise ValueError("Unexpected file list after applying the V40 changes")
        for name, digest in expected.items():
            compile(checked(server / name, digest), name, "exec")
        # A companion may be absent in a CN-only source checkout.
        extras = [HERE.parent / "locale" / name for name in ("relic_en40.py", "tips_en40.py")]
        extras.append(HERE.parent / "ui" / "hud_en40.py")
        for lang in extras:
            if not lang.exists() and not lang.is_symlink():
                print(f"{lang.name} absent. Only the CN preset is available.")
                continue
            if not lang.is_file() or lang.resolve() != lang:
                raise ValueError("The English companion must be a regular file")
            content = lang.read_bytes().replace(b"\r\n", b"\n")
            compile(content, lang.name, "exec")
            (server / lang.name).write_bytes(content)
        (root / "runtime").mkdir()
        (root / "restore").mkdir()
        shutil.copytree(root, destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Upstream server/ at " + BASE)
    parser.add_argument("output", type=Path, help="New profile path ending in play_avatar16")
    args = parser.parse_args()
    path = assemble(args.source, args.output)
    print(f"Prepared {len(list((path / 'server_hand23').glob('*.py')))} Python files under {path}.")
    print("CN tables, level, host adapter, renderer and saves are external inputs.")
