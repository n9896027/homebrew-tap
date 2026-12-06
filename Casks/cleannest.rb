cask "cleannest" do
  version "0.15.0,75"
  sha256 "4c518642d1815c86111853749e9164f299599ed9aa5c1d150a97f4f0884e2537"

  url "https://dl.cleannest.si/releases/download/v#{version.csv.first}/CleanNest-#{version.csv.first}-#{version.csv.second}.pkg"
  name "CleanNest"
  desc "On-device AI runtime control plane and safe storage governance"
  homepage "https://cleannest.si/"

  livecheck do
    url "https://dl.cleannest.si/releases/latest.json"
    regex(/^CleanNest[._-]v?(\d+(?:\.\d+)+)[._-](\d+)\.pkg$/i)
    strategy :json do |json, regex|
      json["assets"]&.filter_map do |asset|
        match = asset["name"]&.match(regex)
        next if match.blank?

        "#{match[1]},#{match[2]}"
      end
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
