cask "cleannest" do
  version "0.15.1,76"
  sha256 "5f3d4623e0e1ecc8b31facd52b933bac8d7f8300764ea3477109bdacec941c7f"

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
