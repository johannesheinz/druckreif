group "default" {
  targets = ["druckreif-golang", "druckreif-rust", "druckreif-golang-typst", "druckreif-rust-typst"]
}

target "image" {
  name       = image
  matrix     = { image = ["druckreif-golang", "druckreif-rust", "druckreif-golang-typst", "druckreif-rust-typst"] }
  context    = "."
  dockerfile = "docker/Dockerfile"
  target     = image
  tags       = ["${image}:latest"]
  labels = {
    "org.opencontainers.image.title"       = image
    "org.opencontainers.image.version"     = "0.1.0"
    "org.opencontainers.image.description" = "Turns Markdown into print-quality PDFs"
    "org.opencontainers.image.licenses"    = "MIT AND GPL-2.0-or-later AND Apache-2.0 AND OFL-1.1"
  }
}
