import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Window {
    id: pill
    objectName: "dictationPill"
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    visible: false
    title: "Goomini Dictée"

    width: Math.max(220, Math.round(body.implicitWidth * backend.uiScale) + 6)
    height: Math.max(44, Math.round(body.implicitHeight * backend.uiScale) + 6)

    function formatDuration(sec) {
        var s = Math.max(0, Math.floor(sec))
        var m = Math.floor(s / 60)
        var r = s % 60
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    function placeOnScreen() {
        var scr = screen
        if (!scr) return
        x = Math.round(scr.virtualX + (scr.width - width) / 2)
        y = Math.round(scr.virtualY + scr.height - height - 68)
    }

    onVisibleChanged: if (visible) placeOnScreen()
    onWidthChanged: if (visible) placeOnScreen()

    Rectangle {
        id: body
        scale: backend.uiScale
        transformOrigin: Item.TopLeft
        implicitWidth: Math.min(460, Math.max(220, row.implicitWidth + 24))
        implicitHeight: 40
        width: implicitWidth
        height: implicitHeight
        radius: 20
        color: backend.theme.card
        border.width: 1.5
        border.color: {
            if (backend.dictationState === "recording") return backend.theme.danger
            if (backend.dictationState === "error") return backend.theme.danger
            if (backend.dictationState === "done") return "#27ae60"
            return backend.theme.accent
        }

        RowLayout {
            id: row
            anchors.centerIn: parent
            spacing: 8

            // Status indicator dot
            Rectangle {
                id: statusDot
                width: 10
                height: 10
                radius: 5
                color: {
                    if (backend.dictationState === "recording") return backend.theme.danger
                    if (backend.dictationState === "processing") return backend.theme.accent
                    if (backend.dictationState === "done") return "#27ae60"
                    if (backend.dictationState === "error") return backend.theme.danger
                    return backend.theme.textMuted
                }

                SequentialAnimation on opacity {
                    running: pill.visible && (backend.dictationState === "recording" || backend.dictationState === "processing")
                    loops: Animation.Infinite
                    NumberAnimation { from: 1.0; to: 0.3; duration: 550 }
                    NumberAnimation { from: 0.3; to: 1.0; duration: 550 }
                }
                onColorChanged: opacity = 1.0
            }

            // Message text
            Text {
                text: {
                    if (backend.dictationState === "recording") {
                        return (backend.dictationMessage || backend.i18n["dictation.listening"]) + "  " + pill.formatDuration(backend.dictationSeconds)
                    }
                    return backend.dictationMessage || backend.i18n["dictation.listening"]
                }
                color: backend.theme.text
                font.pixelSize: 12
                font.weight: Font.Medium
                elide: Text.ElideRight
                Layout.maximumWidth: 280
            }

            // Engine badge while recording/processing
            Rectangle {
                visible: backend.dictationState === "recording" || backend.dictationState === "processing"
                radius: 8
                color: backend.theme.surfaceAlt
                border.color: backend.theme.border
                border.width: 1
                implicitWidth: engText.implicitWidth + 10
                implicitHeight: 19
                Text {
                    id: engText
                    anchors.centerIn: parent
                    text: backend.dictationBackendLabel
                    color: backend.theme.textMuted
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                }
            }

            // Cancel button (recording only)
            Rectangle {
                visible: backend.dictationState === "recording"
                width: 22
                height: 22
                radius: 11
                color: cancelMouse.containsMouse ? backend.theme.surfaceAlt : "transparent"
                IconGlyph {
                    anchors.centerIn: parent
                    name: "close"
                    size: 12
                    color: backend.theme.textMuted
                }
                MouseArea {
                    id: cancelMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: backend.cancelDictation()
                }
            }

            // Stop & transcribe button (recording only)
            Rectangle {
                visible: backend.dictationState === "recording"
                width: 24
                height: 24
                radius: 12
                color: stopMouse.containsMouse ? backend.theme.accentHover : backend.theme.accent
                IconGlyph {
                    anchors.centerIn: parent
                    name: "stop"
                    size: 10
                    color: "#ffffff"
                }
                MouseArea {
                    id: stopMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: backend.toggleDictation(backend.dictationMode)
                }
            }
        }
    }
}
