import QtQuick

Item {
    id: root
    property string name: ""
    property color color: backend ? backend.theme.text : "#eff0f1"
    property int size: 16

    implicitWidth: size
    implicitHeight: size
    width: size
    height: size

    function svgBody(iconName, strokeColor) {
        var s = strokeColor.toString()
        switch (iconName) {
        case "attach":
            return '<path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        case "camera":
            return '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="12" cy="13" r="4" fill="none" stroke="' + s + '" stroke-width="2"/>'
        case "clipboard":
            return '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><rect x="8" y="2" width="8" height="4" rx="1" ry="1" fill="none" stroke="' + s + '" stroke-width="2"/>'
        case "mic":
            return '<path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M19 10v2a7 7 0 0 1-14 0v-2" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="19" x2="12" y2="23" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="8" y1="23" x2="16" y2="23" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "stop":
            return '<rect x="5" y="5" width="14" height="14" rx="2" fill="' + s + '"/>'
        case "brain":
            return '<path d="M9.5 3a3.5 3.5 0 0 0-3.4 2.7A3 3 0 0 0 4 8.5a3 3 0 0 0 .8 2A3.2 3.2 0 0 0 4 12.7a3.3 3.3 0 0 0 2 3A3 3 0 0 0 9 19h1V3zM14.5 3a3.5 3.5 0 0 1 3.4 2.7A3 3 0 0 1 20 8.5a3 3 0 0 1-.8 2A3.2 3.2 0 0 1 20 12.7a3.3 3.3 0 0 1-2 3A3 3 0 0 1 15 19h-1V3z" fill="none" stroke="' + s + '" stroke-width="1.8" stroke-linejoin="round"/>'
        case "folder":
            return '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        case "settings":
            return '<circle cx="12" cy="12" r="3" fill="none" stroke="' + s + '" stroke-width="2"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" fill="none" stroke="' + s + '" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
        case "refresh":
            return '<polyline points="23 4 23 10 17 10" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        case "switch":
            return '<polyline points="17 1 21 5 17 9" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M3 11V9a4 4 0 0 1 4-4h14" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><polyline points="7 23 3 19 7 15" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 13v2a4 4 0 0 1-4 4H3" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "hud":
            return '<rect x="2" y="5" width="20" height="14" rx="3" fill="none" stroke="' + s + '" stroke-width="2"/><line x1="6" y1="12" x2="14" y2="12" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "compact":
            return '<rect x="3" y="9" width="18" height="6" rx="2" fill="none" stroke="' + s + '" stroke-width="2"/><line x1="6" y1="12" x2="14" y2="12" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "detailed":
            return '<line x1="4" y1="6" x2="20" y2="6" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="12" x2="20" y2="12" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="4" y1="18" x2="20" y2="18" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "float":
            return '<rect x="3" y="3" width="18" height="18" rx="2" fill="none" stroke="' + s + '" stroke-width="2"/><rect x="10" y="10" width="8" height="8" rx="1" fill="' + s + '"/>'
        case "maximize":
            return '<polyline points="15 3 21 3 21 9" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="9 21 3 21 3 15" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><line x1="21" y1="3" x2="14" y2="10" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="3" y1="21" x2="10" y2="14" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "copy":
            return '<rect x="9" y="9" width="13" height="13" rx="2" fill="none" stroke="' + s + '" stroke-width="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" fill="none" stroke="' + s + '" stroke-width="2"/>'
        case "edit":
            return '<path d="M12 20h9" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linejoin="round"/>'
        case "close":
            return '<line x1="18" y1="6" x2="6" y2="18" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="6" y1="6" x2="18" y2="18" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "plus":
            return '<line x1="12" y1="5" x2="12" y2="19" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="5" y1="12" x2="19" y2="12" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "file":
            return '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linejoin="round"/><polyline points="14 2 14 8 20 8" fill="none" stroke="' + s + '" stroke-width="2" stroke-linejoin="round"/>'
        case "image":
            return '<rect x="3" y="3" width="18" height="18" rx="2" fill="none" stroke="' + s + '" stroke-width="2"/><circle cx="8.5" cy="8.5" r="1.5" fill="' + s + '"/><polyline points="21 15 16 10 5 21" fill="none" stroke="' + s + '" stroke-width="2" stroke-linejoin="round"/>'
        case "spark":
            return '<path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8z" fill="none" stroke="' + s + '" stroke-width="1.9" stroke-linejoin="round"/>'
        case "shield":
            return '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        case "globe":
            return '<circle cx="12" cy="12" r="10" fill="none" stroke="' + s + '" stroke-width="1.9"/><line x1="2" y1="12" x2="22" y2="12" stroke="' + s + '" stroke-width="1.8"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" fill="none" stroke="' + s + '" stroke-width="1.8"/>'
        case "sidebar":
            return '<rect x="3" y="4" width="18" height="16" rx="2" fill="none" stroke="' + s + '" stroke-width="2"/><line x1="9" y1="4" x2="9" y2="20" stroke="' + s + '" stroke-width="2"/>'
        case "fork":
            return '<circle cx="12" cy="18" r="2.5" fill="none" stroke="' + s + '" stroke-width="2"/><circle cx="6" cy="6" r="2.5" fill="none" stroke="' + s + '" stroke-width="2"/><circle cx="18" cy="6" r="2.5" fill="none" stroke="' + s + '" stroke-width="2"/><path d="M18 8.5v1a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3v-1M12 12.5v3" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "sun":
            return '<circle cx="12" cy="12" r="4.5" fill="none" stroke="' + s + '" stroke-width="2"/><line x1="12" y1="2" x2="12" y2="5" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="12" y1="19" x2="12" y2="22" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="4.22" y1="4.22" x2="6.34" y2="6.34" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="17.66" y1="17.66" x2="19.78" y2="19.78" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="2" y1="12" x2="5" y2="12" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="19" y1="12" x2="22" y2="12" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="4.22" y1="19.78" x2="6.34" y2="17.66" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/><line x1="17.66" y1="6.34" x2="19.78" y2="4.22" stroke="' + s + '" stroke-width="2" stroke-linecap="round"/>'
        case "moon":
            return '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" fill="none" stroke="' + s + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        case "theme_auto":
            return '<circle cx="12" cy="12" r="9" fill="none" stroke="' + s + '" stroke-width="2"/><path d="M12 3a9 9 0 0 1 0 18z" fill="' + s + '"/>'
        default:
            return '<circle cx="12" cy="12" r="5" fill="none" stroke="' + s + '" stroke-width="2"/>'
        }
    }

    Image {
        anchors.fill: parent
        sourceSize.width: root.size * 2
        sourceSize.height: root.size * 2
        smooth: true
        source: "data:image/svg+xml;utf8," + encodeURIComponent(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">' +
            root.svgBody(root.name, root.color) +
            '</svg>'
        )
    }
}
