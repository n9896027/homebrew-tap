cask "cleannest" do
  version "0.16.0,79"
  sha256 "b55e25baa902b73577f5e534b2b494d50725db81c7e08b6e275074cb4f0729f5"

  url "https://dl.cleannest.si/releases/download/v#{version.csv.first}/CleanNest-#{version.csv.first}-#{version.csv.second}.pkg"
  name "CleanNest"
  desc "On-device AI runtime control plane and safe storage governance"
  homepage "https://cleannest.si/"

  livecheck do
    url "https://dl.cleannest.si/releases/latest.json"
    regex(/^CleanNest[._-]v?(\d+(?:\.\d+)+)[._-](\d+)\.pkg$/i)
    strategy :json do |json, regex|
      next [] if json["draft"] != false || json["prerelease"] != false

      pkgs = Array(json["assets"]).select { |asset| asset["name"].to_s.downcase.end_with?(".pkg") }
      next [] unless pkgs.one?

      asset = pkgs.first
      match = asset["name"].match(regex)
      next [] if match.nil? || json["tag_name"] != "v#{match[1]}"
      next [] if asset["state"] != "uploaded"
      next [] unless asset["digest"].to_s.match?(/\Asha256:[0-9a-f]{64}\z/)

      ["#{match[1]},#{match[2]}"]
    end
  end

  depends_on macos: :sonoma

  pkg "CleanNest-#{version.csv.first}-#{version.csv.second}.pkg"
  binary "#{appdir}/CleanNest.app/Contents/Helpers/cleannest"

  uninstall quit:    [
              "com.zone.cleannest",
              "com.zone.cleannest.loginitem",
            ],
            pkgutil: "com.zone.cleannest.pkg"

  zap trash: [
    "~/Library/Application Support/CleanNest",
    "~/Library/Caches/com.zone.cleannest",
    "~/Library/Preferences/com.zone.cleannest.plist",
    "~/Library/Saved Application State/com.zone.cleannest.savedState",
  ]
end
