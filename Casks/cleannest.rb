cask "cleannest" do
  version "0.19.1,84"
  sha256 "5bc79053423c439fbe510d8cbac5f06a06cd236c26287d642a0a069c4a803c6a"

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

      valid_names = assets.all? do |asset|
        name = asset["name"]
        name.is_a?(String) && name.valid_encoding? && !name.strip.empty?
      end
      next reject_release.call("invalid assets") unless valid_names

      # Count ambiguous suffixes too, but match the unmodified name below.
      pkgs = assets.select { |asset| asset["name"].rstrip.downcase.end_with?(".pkg") }
      next reject_release.call("expected one pkg, got #{pkgs.size}") unless pkgs.one?

      asset = pkgs.first
      match = asset["name"].match(regex)
      next reject_release.call("invalid pkg filename") if match.nil?
      next reject_release.call("tag mismatch") if json["tag_name"] != "v#{match[1]}"
      next reject_release.call("state must be uploaded") if asset["state"] != "uploaded"

      digest = asset["digest"]
      next reject_release.call("missing digest") if digest.nil?
      if !digest.is_a?(String) || !digest.ascii_only? || !digest.match?(/\Asha256:[0-9a-f]{64}\z/)
        next reject_release.call("invalid lowercase sha256 digest")
      end

      expected_url = "https://dl.cleannest.si/releases/download/v#{match[1]}/#{asset["name"]}"
      next reject_release.call("invalid pkg download URL") if asset["browser_download_url"] != expected_url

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
    "~/Library/Caches/CleanNest",
    "~/Library/Caches/com.zone.cleannest",
    "~/Library/Preferences/com.zone.cleannest.plist",
    "~/Library/Saved Application State/com.zone.cleannest.savedState",
  ]

  caveats <<~EOS
    If you use fan control, turn it off in CleanNest before upgrading or
    uninstalling. Confirm that all fans are back in automatic mode, then
    quit CleanNest normally. If unsure, leave CleanNest installed.

    The privileged helper com.zone.cleannest.thermal-helper uses a
    recovery journal to return fan control to AppleSMC automatically
    after a crash. Do not force-stop the helper or delete its journal.

    For complete removal, ask CleanNest support to help you unregister
    the helper before uninstalling the app.
    https://github.com/n9896027/CleanNest/issues
  EOS
end
