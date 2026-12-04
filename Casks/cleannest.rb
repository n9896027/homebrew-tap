cask "cleannest" do
  version "0.14.7,72"
  sha256 "401c60c4944e86a836a27b1d9619796c2f1780034b7dad6699a6d24a09533251"

  url "https://github.com/n9896027/CleanNest/releases/download/v#{version.csv.first}/CleanNest-#{version.csv.first}-#{version.csv.second}.pkg"
  name "CleanNest"
  desc "On-device macOS AI runtime control plane and safe storage governance"
  homepage "https://cleannest.si/"

  livecheck do
    url :url
    regex(/^CleanNest[._-]v?(\d+(?:\.\d+)+)[._-](\d+)\.pkg$/i)
    strategy :github_latest do |json, regex|
      json["assets"]&.map do |asset|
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
