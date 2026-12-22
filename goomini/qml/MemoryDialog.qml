import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    title: backend.i18n["memory.title"]
    width: 920
    height: 620
    modal: true
    anchors.centerIn: Overlay.overlay
    closePolicy: Dialog.CloseOnEscape

    property string scopeFilter: "all"   // "all" | "system" | "project"
    property string searchQuery: ""
    property var selectedEntry: null
    property bool dirty: false
    property bool confirmDelete: false

    readonly property var filteredEntries: {
        var out = []
        var q = searchQuery.trim().toLowerCase()
        var list = backend.memoryEntries || []
        for (var i = 0; i < list.length; i++) {
            var e = list[i]
            if (scopeFilter !== "all" && e.scope !== scopeFilter) continue
            if (q && (e.name || "").toLowerCase().indexOf(q) < 0 && (e.path || "").toLowerCase().indexOf(q) < 0 && (e.description || "").toLowerCase().indexOf(q) < 0) continue
            out.push(e)
        }
        return out
    }

    function selectEntry(entry) {
        selectedEntry = entry
        confirmDelete = false
        if (entry) {
            bodyEditor.text = entry.body || ""
            descField.text = entry.description || ""
            globsField.text = entry.globs || ""
            var triggers = ["always_on", "model_decision", "glob", "manual"]
            var idx = triggers.indexOf(entry.trigger || "always_on")
            triggerBox.currentIndex = idx >= 0 ? idx : 0
        } else {
            bodyEditor.text = ""
            descField.text = ""
            globsField.text = ""
            triggerBox.currentIndex = 0
        }
        dirty = false
    }

    function reselectByPath(path) {
        var list = backend.memoryEntries || []
        for (var i = 0; i < list.length; i++) {
            if (list[i].path === path) {
                selectEntry(list[i])
                return
            }
        }
        selectEntry(list.length > 0 ? list[0] : null)
    }

    function saveCurrent() {
        if (!selectedEntry) return
        var triggers = ["always_on", "model_decision", "glob", "manual"]
        var trig = triggers[triggerBox.currentIndex] || "always_on"
        var p = selectedEntry.path
        var ok = backend.saveMemoryEntry(
            p,
            bodyEditor.text,
            trig,
            descField.text,
            globsField.text,
            Boolean(selectedEntry.requiresFrontmatter)
        )
        if (ok) {
            dirty = false
            reselectByPath(p)
        }
    }

    onOpened: {
        backend.refreshMemory()
        if (!selectedEntry && filteredEntries.length > 0) {
            selectEntry(filteredEntries[0])
        } else if (selectedEntry) {
            reselectByPath(selectedEntry.path)
        }
    }

    background: Rectangle {
        radius: 12
        color: backend.theme.card
        border.color: backend.theme.border
        border.width: 1
    }

    header: Rectangle {
        implicitHeight: 50
        color: "transparent"

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 12
            spacing: 10

            Text {
                text: backend.i18n["memory.title"]
                color: backend.theme.text
                font.pixelSize: 15
                font.weight: Font.Bold
            }

            Rectangle {
                radius: 6
                color: backend.memoryTokenTotal > 18000 ? backend.theme.danger : backend.theme.surfaceAlt
                implicitWidth: tokLbl.implicitWidth + 12
                implicitHeight: 22

                Text {
                    id: tokLbl
                    anchors.centerIn: parent
                    text: "~" + backend.memoryTokenTotal + " / 20 000 tokens"
                    color: backend.memoryTokenTotal > 18000 ? "#ffffff" : backend.theme.textMuted
                    font.pixelSize: 11
                    font.weight: Font.Medium
                }
            }

            Item { Layout.fillWidth: true }

            Button {
                text: backend.i18n["memory.new"]
                onClicked: newDialog.open()
                background: Rectangle {
                    radius: 6
                    color: parent.hovered ? backend.theme.accentHover : backend.theme.accent
                }
                contentItem: Text {
                    text: parent.text
                    color: "#ffffff"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }

            ToolButton {
                text: "↻"
                ToolTip.visible: hovered
                ToolTip.text: backend.i18n["common.refresh"]
                onClicked: {
                    var p = root.selectedEntry ? root.selectedEntry.path : ""
                    backend.refreshMemory()
                    root.reselectByPath(p)
                }
            }

            ToolButton {
                text: "×"
                onClicked: root.close()
            }
        }
    }

    contentItem: ColumnLayout {
        spacing: 8

        // Scope filter tabs + search
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Repeater {
                model: [
                    { id: "all", label: backend.i18n["common.all"] },
                    { id: "system", label: backend.i18n["common.system"] },
                    { id: "project", label: backend.i18n["common.project"] + " : " + backend.currentCwdShort }
                ]
                Button {
                    required property var modelData
                    text: modelData.label
                    onClicked: root.scopeFilter = modelData.id
                    background: Rectangle {
                        radius: 6
                        color: root.scopeFilter === modelData.id ? backend.theme.accentSoft
                             : (parent.hovered ? backend.theme.cardHover : backend.theme.surfaceAlt)
                        border.color: root.scopeFilter === modelData.id ? backend.theme.accent : backend.theme.border
                        border.width: 1
                    }
                    contentItem: Text {
                        text: parent.text
                        color: backend.theme.text
                        font.pixelSize: 11
                        font.weight: root.scopeFilter === modelData.id ? Font.DemiBold : Font.Normal
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }

            TextField {
                Layout.fillWidth: true
                placeholderText: backend.i18n["memory.search_placeholder"]
                placeholderTextColor: backend.theme.textMuted
                color: backend.theme.text
                font.pixelSize: 12
                onTextChanged: root.searchQuery = text
                background: Rectangle {
                    radius: 6
                    color: backend.theme.surface
                    border.color: backend.theme.border
                    border.width: 1
                }
            }
        }

        // Main split area
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10

            // Left list
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 270
                radius: 8
                color: backend.theme.surface
                border.color: backend.theme.border
                border.width: 1
                clip: true

                Text {
                    anchors.centerIn: parent
                    width: parent.width - 24
                    visible: root.filteredEntries.length === 0
                    text: backend.i18n["memory.empty"]
                    color: backend.theme.textMuted
                    font.pixelSize: 11
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                }

                ListView {
                    anchors.fill: parent
                    anchors.margins: 6
                    spacing: 4
                    clip: true
                    model: root.filteredEntries
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool isSel: Boolean(root.selectedEntry && root.selectedEntry.path === modelData.path)
                        width: ListView.view ? ListView.view.width : 250
                        radius: 6
                        color: isSel ? backend.theme.accentSoft : (mArea.containsMouse ? backend.theme.cardHover : "transparent")
                        border.color: modelData.validFrontmatter ? (isSel ? backend.theme.accent : "transparent") : backend.theme.warning
                        border.width: 1
                        implicitHeight: rowCol.implicitHeight + 12

                        ColumnLayout {
                            id: rowCol
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 6
                            spacing: 3

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 5
                                Text {
                                    Layout.fillWidth: true
                                    text: (modelData.validFrontmatter ? "" : "⚠ ") + modelData.name
                                    color: backend.theme.text
                                    font.pixelSize: 12
                                    font.weight: isSel ? Font.DemiBold : Font.Normal
                                    elide: Text.ElideRight
                                }
                                Text {
                                    text: "~" + modelData.tokenEstimate + "t"
                                    color: backend.theme.textMuted
                                    font.pixelSize: 10
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 4
                                Rectangle {
                                    radius: 4
                                    color: modelData.scope === "system" ? backend.theme.surfaceAlt : backend.theme.accentSoft
                                    implicitWidth: scLbl.implicitWidth + 8
                                    implicitHeight: 16
                                    Text {
                                        id: scLbl
                                        anchors.centerIn: parent
                                        text: modelData.scope === "system" ? backend.i18n["common.system"] : backend.i18n["common.project"]
                                        color: backend.theme.textMuted
                                        font.pixelSize: 9
                                    }
                                }
                                Rectangle {
                                    radius: 4
                                    color: backend.theme.surfaceAlt
                                    implicitWidth: kLbl.implicitWidth + 8
                                    implicitHeight: 16
                                    Text {
                                        id: kLbl
                                        anchors.centerIn: parent
                                        text: modelData.kind === "rule" ? backend.i18n["memory.kind_rule"] : (modelData.kind === "knowledge" ? backend.i18n["memory.kind_knowledge"] : backend.i18n["memory.kind_always"])
                                        color: backend.theme.textMuted
                                        font.pixelSize: 9
                                    }
                                }
                                Text {
                                    visible: Boolean(modelData.requiresFrontmatter)
                                    text: modelData.trigger || backend.i18n["memory.no_trigger"]
                                    color: modelData.validFrontmatter ? backend.theme.accent : backend.theme.warning
                                    font.pixelSize: 9
                                }
                            }
                        }

                        MouseArea {
                            id: mArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.selectEntry(modelData)
                        }
                    }
                }
            }

            // Right editor pane
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 8
                color: backend.theme.surface
                border.color: backend.theme.border
                border.width: 1

                Text {
                    anchors.centerIn: parent
                    visible: !root.selectedEntry
                    text: backend.i18n["memory.select_hint"]
                    color: backend.theme.textMuted
                    font.pixelSize: 12
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    visible: Boolean(root.selectedEntry)
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text {
                                text: root.selectedEntry ? root.selectedEntry.name : ""
                                color: backend.theme.text
                                font.pixelSize: 13
                                font.weight: Font.Bold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.selectedEntry ? root.selectedEntry.path : ""
                                color: backend.theme.textMuted
                                font.pixelSize: 10
                                font.family: "monospace"
                                elide: Text.ElideMiddle
                            }
                        }
                        ToolButton {
                            text: "⧉"
                            ToolTip.visible: hovered
                            ToolTip.text: backend.i18n["memory.copy_path"]
                            onClicked: {
                                if (root.selectedEntry) backend.copyText(root.selectedEntry.path)
                            }
                        }
                    }

                    // Frontmatter warning if missing/invalid on rules/*.md
                    Rectangle {
                        Layout.fillWidth: true
                        visible: Boolean(root.selectedEntry && root.selectedEntry.requiresFrontmatter && !root.selectedEntry.validFrontmatter)
                        radius: 6
                        color: Qt.rgba(0.96, 0.45, 0.0, 0.16)
                        border.color: backend.theme.warning
                        border.width: 1
                        implicitHeight: warnLbl.implicitHeight + 10
                        Text {
                            id: warnLbl
                            anchors.fill: parent
                            anchors.margins: 5
                            color: backend.theme.warning
                            font.pixelSize: 11
                            wrapMode: Text.Wrap
                            text: backend.i18n["memory.frontmatter_warn"]
                        }
                    }

                    // Frontmatter controls
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Text {
                            visible: Boolean(root.selectedEntry && root.selectedEntry.requiresFrontmatter)
                            text: "Trigger :"
                            color: backend.theme.textMuted
                            font.pixelSize: 11
                        }
                        ComboBox {
                            id: triggerBox
                            visible: Boolean(root.selectedEntry && root.selectedEntry.requiresFrontmatter)
                            Layout.preferredWidth: 145
                            model: ["always_on", "model_decision", "glob", "manual"]
                            onActivated: root.dirty = true
                        }
                        TextField {
                            id: descField
                            Layout.fillWidth: true
                            placeholderText: backend.i18n["memory.desc_placeholder"]
                            placeholderTextColor: backend.theme.textMuted
                            color: backend.theme.text
                            font.pixelSize: 11
                            onTextEdited: root.dirty = true
                        }
                        TextField {
                            id: globsField
                            visible: Boolean(root.selectedEntry && root.selectedEntry.requiresFrontmatter && triggerBox.currentIndex === 2)
                            Layout.preferredWidth: 140
                            placeholderText: "*.py, *.qml"
                            placeholderTextColor: backend.theme.textMuted
                            color: backend.theme.text
                            font.pixelSize: 11
                            onTextEdited: root.dirty = true
                        }
                    }

                    // Markdown editor
                    ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        TextArea {
                            id: bodyEditor
                            color: backend.theme.text
                            font.family: "monospace"
                            font.pixelSize: 12
                            wrapMode: TextEdit.Wrap
                            selectByMouse: true
                            placeholderText: backend.i18n["memory.body_placeholder"]
                            placeholderTextColor: backend.theme.textMuted
                            onTextChanged: root.dirty = true
                            background: Rectangle {
                                radius: 6
                                color: backend.theme.codeBg
                                border.color: bodyEditor.activeFocus ? backend.theme.accent : backend.theme.border
                                border.width: 1
                            }
                        }
                    }

                    // Footer actions
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Text {
                            Layout.fillWidth: true
                            text: root.dirty ? backend.i18n["memory.unsaved"] : (backend.memoryStatus || "")
                            color: root.dirty ? backend.theme.warning : backend.theme.textMuted
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }

                        Button {
                            visible: !root.confirmDelete
                            text: backend.i18n["common.delete"]
                            onClicked: root.confirmDelete = true
                        }
                        Button {
                            visible: root.confirmDelete
                            text: backend.i18n["memory.confirm_delete"]
                            background: Rectangle { radius: 6; color: backend.theme.danger }
                            contentItem: Text {
                                text: parent.text
                                color: "#ffffff"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: {
                                if (root.selectedEntry && backend.deleteMemoryEntry(root.selectedEntry.path)) {
                                    root.selectEntry(null)
                                    root.reselectByPath("")
                                }
                                root.confirmDelete = false
                            }
                        }
                        Button {
                            visible: root.confirmDelete
                            text: backend.i18n["common.cancel"]
                            onClicked: root.confirmDelete = false
                        }

                        Button {
                            text: backend.i18n["common.save"]
                            enabled: Boolean(root.selectedEntry)
                            background: Rectangle {
                                radius: 6
                                color: parent.hovered ? backend.theme.accentHover : backend.theme.accent
                            }
                            contentItem: Text {
                                text: parent.text
                                color: "#ffffff"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: root.saveCurrent()
                        }
                    }
                }
            }
        }
    }

    // Inline create dialog
    Dialog {
        id: newDialog
        title: backend.i18n["memory.new_title"]
        width: 440
        modal: true
        anchors.centerIn: Overlay.overlay

        footer: Rectangle {
            implicitHeight: 46
            color: "transparent"
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 14
                spacing: 8
                Item { Layout.fillWidth: true }
                Button { text: backend.i18n["common.cancel"]; onClicked: newDialog.reject() }
                Button {
                    text: backend.i18n["common.ok"]
                    onClicked: newDialog.accept()
                    background: Rectangle { radius: 6; color: parent.hovered ? backend.theme.accentHover : backend.theme.accent }
                    contentItem: Text { text: parent.text; color: "#ffffff"; font.pixelSize: 12; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
            }
        }

        onAccepted: {
            var scopes = ["system", "project"]
            var kinds = ["rule", "file", "knowledge"]
            var triggers = ["always_on", "model_decision", "glob", "manual"]
            var scope = scopes[newScopeBox.currentIndex] || "system"
            var kind = kinds[newKindBox.currentIndex] || "rule"
            if (scope === "project" && kind === "knowledge") {
                kind = "rule"
            }
            var trig = triggers[newTriggerBox.currentIndex] || "always_on"
            var createdPath = backend.createMemoryEntry(scope, kind, newNameField.text, trig, newDescField.text, "", "")
            if (createdPath) {
                newNameField.text = ""
                newDescField.text = ""
                root.reselectByPath(createdPath)
            }
        }

        background: Rectangle {
            radius: 10
            color: backend.theme.card
            border.color: backend.theme.border
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                Text { Layout.preferredWidth: 80; text: backend.i18n["memory.scope"]; color: backend.theme.text; font.pixelSize: 12 }
                ComboBox {
                    id: newScopeBox
                    Layout.fillWidth: true
                    model: [backend.i18n["memory.scope_system"], backend.i18n["common.project"] + " (" + backend.currentCwdShort + ")"]
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Text { Layout.preferredWidth: 80; text: backend.i18n["memory.type"]; color: backend.theme.text; font.pixelSize: 12 }
                ComboBox {
                    id: newKindBox
                    Layout.fillWidth: true
                    model: [backend.i18n["memory.type_rule"], backend.i18n["memory.type_file"], backend.i18n["memory.type_knowledge"]]
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Text { Layout.preferredWidth: 80; text: backend.i18n["memory.name"]; color: backend.theme.text; font.pixelSize: 12 }
                TextField {
                    id: newNameField
                    Layout.fillWidth: true
                    placeholderText: newKindBox.currentIndex === 1 ? "AGENTS.md ou GEMINI.md" : "ex: style-code"
                }
            }

            RowLayout {
                Layout.fillWidth: true
                visible: newKindBox.currentIndex === 0
                Text { Layout.preferredWidth: 80; text: "Trigger"; color: backend.theme.text; font.pixelSize: 12 }
                ComboBox {
                    id: newTriggerBox
                    Layout.fillWidth: true
                    model: ["always_on", "model_decision", "glob", "manual"]
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Text { Layout.preferredWidth: 80; text: backend.i18n["memory.description"]; color: backend.theme.text; font.pixelSize: 12 }
                TextField {
                    id: newDescField
                    Layout.fillWidth: true
                    placeholderText: backend.i18n["memory.desc_optional"]
                }
            }
        }
    }
}
