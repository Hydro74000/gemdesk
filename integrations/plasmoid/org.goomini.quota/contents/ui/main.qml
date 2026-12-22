import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property var usageGroups: []
    property int primary5h: -1
    property int primaryWeekly: -1
    property string errorText: ""
    property string lastUpdated: ""

    readonly property string usageCmd: "PATH=\"$HOME/.local/bin:$PATH\" agy usage --json"

    function quotaColor(pct) {
        if (pct < 0) return Kirigami.Theme.disabledTextColor
        if (pct < 15) return Kirigami.Theme.negativeTextColor
        if (pct < 35) return Kirigami.Theme.neutralTextColor
        return Kirigami.Theme.highlightColor
    }

    function refreshQuota() {
        executable.connectSource(root.usageCmd)
    }

    function launch(args) {
        executable.connectSource("PATH=\"$HOME/.local/bin:$PATH\" goomini " + args + " >/dev/null 2>&1 &")
    }

    function parseUsage(stdout) {
        try {
            var data = JSON.parse(stdout)
            var groups = (((data || {}).command || {}).data || {}).groups || []
            root.usageGroups = groups
            root.errorText = ""

            var p5 = -1
            var pw = -1
            for (var i = 0; i < groups.length; i++) {
                var g = groups[i]
                var isGemini = (g.name || "").toLowerCase().indexOf("gemini") >= 0
                var buckets = g.buckets || []
                for (var j = 0; j < buckets.length; j++) {
                    var b = buckets[j]
                    var pct = Math.max(0, Math.min(100, Math.round((b.remaining_fraction || 0) * 100)))
                    if (b.window === "5h" && (isGemini || p5 < 0)) p5 = pct
                    if (b.window === "weekly" && (isGemini || pw < 0)) pw = pct
                }
            }
            root.primary5h = p5
            root.primaryWeekly = pw
            var d = new Date()
            root.lastUpdated = Qt.formatTime(d, "hh:mm")
        } catch (e) {
            root.errorText = "Impossible de lire agy usage"
        }
    }

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []
        onNewData: (sourceName, data) => {
            var stdout = data["stdout"] || ""
            if (sourceName === root.usageCmd) {
                if (stdout.trim().length > 0) {
                    root.parseUsage(stdout)
                } else {
                    root.errorText = (data["stderr"] || "agy indisponible").trim()
                }
            }
            disconnectSource(sourceName)
        }
    }

    Timer {
        interval: 120000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refreshQuota()
    }

    toolTipMainText: "Goomini — Quota Gemini"
    toolTipSubText: root.primary5h >= 0
        ? ("Fenêtre 5h : " + root.primary5h + "% · Semaine : " + root.primaryWeekly + "%")
        : (root.errorText || "Chargement…")

    compactRepresentation: MouseArea {
        id: compactMouse
        Layout.minimumWidth: compactRow.implicitWidth + Kirigami.Units.smallSpacing * 2
        Layout.preferredWidth: Layout.minimumWidth
        Layout.fillHeight: true
        onClicked: root.expanded = !root.expanded

        RowLayout {
            id: compactRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Icon {
                source: "org.goomini"
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
            }

            PlasmaComponents.Label {
                text: root.primary5h >= 0 ? (root.primary5h + "%") : "—"
                font.bold: true
                color: root.quotaColor(root.primary5h)
            }
        }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 18
        Layout.preferredHeight: fullCol.implicitHeight + Kirigami.Units.largeSpacing * 2
        Layout.minimumWidth: Kirigami.Units.gridUnit * 15
        Layout.minimumHeight: Layout.preferredHeight

        ColumnLayout {
            id: fullCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.mediumSpacing

            RowLayout {
                Layout.fillWidth: true
                Kirigami.Icon {
                    source: "org.goomini"
                    Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                    Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    PlasmaComponents.Label {
                        text: "Goomini"
                        font.bold: true
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize + 2
                    }
                    PlasmaComponents.Label {
                        text: root.lastUpdated ? ("Mis à jour à " + root.lastUpdated) : "Quotas agy-cli"
                        opacity: 0.7
                        font.pointSize: Kirigami.Theme.smallFont.pointSize
                    }
                }
                PlasmaComponents.ToolButton {
                    icon.name: "view-refresh"
                    onClicked: root.refreshQuota()
                }
            }

            PlasmaComponents.Label {
                Layout.fillWidth: true
                visible: Boolean(root.errorText)
                text: root.errorText
                color: Kirigami.Theme.negativeTextColor
                wrapMode: Text.Wrap
            }

            Repeater {
                model: root.usageGroups

                ColumnLayout {
                    Layout.fillWidth: true
                    required property var modelData
                    spacing: Kirigami.Units.smallSpacing

                    PlasmaComponents.Label {
                        text: modelData.name || ""
                        font.bold: true
                    }

                    Repeater {
                        model: modelData.buckets || []

                        ColumnLayout {
                            Layout.fillWidth: true
                            required property var modelData
                            spacing: 2

                            readonly property int pct: Math.max(0, Math.min(100, Math.round((modelData.remaining_fraction || 0) * 100)))

                            RowLayout {
                                Layout.fillWidth: true
                                PlasmaComponents.Label {
                                    Layout.fillWidth: true
                                    text: modelData.window === "5h" ? "Fenêtre 5h" : (modelData.window === "weekly" ? "Hebdomadaire" : modelData.name)
                                    opacity: 0.85
                                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                                }
                                PlasmaComponents.Label {
                                    text: pct + "%"
                                    font.bold: true
                                    color: root.quotaColor(pct)
                                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                                }
                            }

                            PlasmaComponents.ProgressBar {
                                Layout.fillWidth: true
                                from: 0
                                to: 1
                                value: Math.max(0, Math.min(1, modelData.remaining_fraction || 0))
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                PlasmaComponents.Button {
                    Layout.fillWidth: true
                    icon.name: "window-new"
                    text: "Ouvrir"
                    onClicked: {
                        root.launch("--show")
                        root.expanded = false
                    }
                }
                PlasmaComponents.Button {
                    Layout.fillWidth: true
                    icon.name: "edit-find"
                    text: "HUD"
                    onClicked: {
                        root.launch("--toggle-hud")
                        root.expanded = false
                    }
                }
                PlasmaComponents.Button {
                    icon.name: "spectacle"
                    PlasmaComponents.ToolTip.text: "Capturer et demander"
                    onClicked: {
                        root.launch("--capture")
                        root.expanded = false
                    }
                }
            }
        }
    }
}
