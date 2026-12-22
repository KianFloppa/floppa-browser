// Icon and Windows version info for FloppaUpdate.exe
fn main() {
    let v = env!("CARGO_PKG_VERSION");
    let dir = std::env::var("CARGO_MANIFEST_DIR").unwrap().replace('\\', "/");
    let commas = format!("{},0", v.replace('.', ","));
    let rc = format!(
        r#"1 ICON "{dir}/../installer/floppa.ico"
1 24 "{dir}/app.manifest"
1 VERSIONINFO
FILEVERSION {commas}
PRODUCTVERSION {commas}
FILEOS 0x40004L
FILETYPE 0x1L
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904B0"
    BEGIN
      VALUE "CompanyName", "KianFloppa"
      VALUE "FileDescription", "Floppa Browser Updates"
      VALUE "FileVersion", "{v}"
      VALUE "OriginalFilename", "FloppaUpdate.exe"
      VALUE "ProductName", "Floppa Browser"
      VALUE "ProductVersion", "{v}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 1200
  END
END
"#
    );
    let out = std::path::PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("app.rc");
    std::fs::write(&out, rc).unwrap();
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=../installer/floppa.ico");
    embed_resource::compile(&out, embed_resource::NONE).manifest_optional().unwrap();
}
