cask "cleannest" do
  version "0.17.0,80"
  sha256 "ed8a232f42d641aac88763f43692be025965c2ea57ffbcb9db289c296213163a"

  url "https://dl.cleannest.si/releases/download/v#{version.csv.first}/CleanNest-#{version.csv.first}-#{version.csv.second}.pkg"
  name "CleanNest"
  desc "On-device AI runtime control plane and safe storage governance"
  homepage "https://cleannest.si/"

  livecheck do
    url "https://dl.cleannest.si/releases/latest.json"
    regex(/\ACleanNest-(\d+\.\d+\.\d+)-(\d+)\.pkg\z/)
    strategy :json do |json, regex, &on_rejection|
      # The offline checker supplies a callback. Homebrew only receives the version array.
      reject_release = lambda do |reason|
        on_rejection&.call(reason)
        []
      end
      next reject_release.call("expected release object") unless json.is_a?(Hash)
      next reject_release.call("draft must be false") if json["draft"] != false
      next reject_release.call("prerelease must be false") if json["prerelease"] != false

      assets = json["assets"]
      if !assets.is_a?(Array) || !assets.all?(Hash)
        next reject_release.call("invalid assets")
      end

      pkgs = assets.select { |asset| asset["name"].to_s.downcase.end_with?(".pkg") }
      next reject_release.call("expected one pkg, got #{pkgs.size}") unless pkgs.one?

      asset = pkgs.first
      match = asset["name"].match(regex)
      next reject_release.call("invalid pkg filename") if match.nil?
      next reject_release.call("tag mismatch") if json["tag_name"] != "v#{match[1]}"
      next reject_release.call("state must be uploaded") if asset["state"] != "uploaded"
      next reject_release.call("missing digest") if asset["digest"].nil?
      unless asset["digest"].to_s.match?(/\Asha256:[0-9a-f]{64}\z/)
        next reject_release.call("invalid lowercase sha256 digest")
      end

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
