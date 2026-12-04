cask "cleannest" do
  version "0.14.6,71"
  sha256 "8e1327500d11bc0478be42380ad310dd5db767f591de1e014930d567d4bb98a0"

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
