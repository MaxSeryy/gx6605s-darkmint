"""Single-command automated build pipeline for both T2box Dark Mint firmware images."""
import build_redesign
import build_kernel_patch


def main() -> None:
    print("============================================================")
    print(" Stage 1/2: Building Clean Final (LOGO + ROOT cramfs)       ")
    print("============================================================")
    build_redesign.main()

    print("\n============================================================")
    print(" Stage 2/2: Building Patched Kernel Image (ecos.bin + ROOT) ")
    print("============================================================")
    build_kernel_patch.main()

    print("\nAll firmware builds completed and verified successfully.")


if __name__ == "__main__":
    main()
