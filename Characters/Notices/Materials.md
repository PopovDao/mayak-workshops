# Warden source record

These credits cover the sample in the library, its palette variants and the engine examples. The [asset inventory](../../Packaging/character-files.json) pins the distributed GLBs, FBX and compressed motion data by SHA-256.

| Part | Origin and terms |
| --- | --- |
| Base body | Generated in Blender with [MPFB](https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md). The default character data is CC0. The GPL extension is separate and is not shipped here. |
| Clothing | The [MakeHuman Suits 02 pack](https://static.makehumancommunity.org/assets/assetpacks/suits02.html) has multiple editions. This example uses the [CC0 edition](https://files.makehumancommunity.org/asset_packs/suits02/suits02_cc0.zip). Donitz made the robe and hood, and Rehman Polanski made the trousers and boots. [Wardrobe.json](Wardrobe.json) records the archive and selected files. |
| Equipment and styling | [The Blender recipe](../Blender/warden.py) adds the equipment, shapes, finish and palette and fits the pieces to the rig. Mayak code and original contributions are available under the [MIT license](../../LICENSE). |
| Motion | The twelve clips draw from the [Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) and [Universal Animation Library 2](https://quaternius.com/packs/universalanimationlibrary2.html) by Quaternius, CC0. See the supplied [first](UAL1-License.txt) and [second](UAL2-License.txt) notices. A compact selection of channels is stored in Library/movement.json.gz. |
| Joint naming | The joint mapping tables are derived from [Humanoit game.js](https://github.com/azakhary/humanoit/blob/7c9c8984a696cb7cc65d9bc0a5bf421b79cc6da4/src/rig/game.js). The [MIT notice](Humanoit.txt) covers those tables. The Warden uses no Humanoit geometry. |

[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) is a public domain dedication. Preserve applicable notices for the code, tools and any additional assets you use.

## Optional tools and other characters

The [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator) and [Humanoit Companion](https://github.com/azakhary/humanoit/blob/main/docs/companion.md) run separately under their own terms. The runtime contains no Humanoit character packs. Review [Humanoit asset licenses](https://github.com/azakhary/humanoit/blob/main/LICENSES.md) for each new pack. A bone naming profile such as Mixamo or UE5 describes a naming convention. It makes no claim about the source of a model or rights to use it.

Keep source records for your own meshes, images and animations. A successful import or technical validation cannot establish redistribution rights.
