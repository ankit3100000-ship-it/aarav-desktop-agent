import QtQuick
import QtQuick3D
import QtQuick3D.AssetUtils

Item {
    id: root
    property url character
    property real tall: 1.9        // metres shown from the floor to the top
    property real facing: 0
    property vector3d hipsAt
    property string hipsName
    property string sign: ""       // the text of the microphone sign
    property color signColour: "#444"
    property string problem: body.status === RuntimeLoader.Error ? body.errorString : ""
    property bool ready: false

    property var bones: ({})
    property var faces: ({})

    // Called once after loading: remember the parts that move.
    function collect(node) {
        if (node.objectName) bones[node.objectName] = node
        if (node.morphTargets)
            for (const shape of node.morphTargets)
                (faces[shape.objectName] = faces[shape.objectName] || []).push(shape)
        for (const child of node.children) collect(child)
    }
    // turns: [[node name, w, x, y, z], ...]   shapes: [[face shape, strength], ...]
    function show(turns, shapes) {
        for (const t of turns)
            if (bones[t[0]]) bones[t[0]].rotation = Qt.quaternion(t[1], t[2], t[3], t[4])
        for (const s of shapes)
            for (const shape of faces[s[0]] || []) shape.weight = s[1]
        if (bones[hipsName]) bones[hipsName].position = hipsAt
    }

    View3D {
        anchors.fill: parent
        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
        }
        PerspectiveCamera {
            fieldOfView: 16
            position: Qt.vector3d(0, root.tall * 0.47, root.tall / 2 / Math.tan(8 * Math.PI / 180))
            clipNear: 0.5
            clipFar: 40
        }
        DirectionalLight { eulerRotation.x: -25; eulerRotation.y: 20; ambientColor: "#808080" }
        RuntimeLoader {
            id: body
            source: root.character
            eulerRotation.y: root.facing
            onStatusChanged: if (status === RuntimeLoader.Success) { root.collect(body); root.ready = true }
        }
    }

    Rectangle {
        objectName: "sign"
        visible: root.sign !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        width: label.implicitWidth + 18
        height: 22
        radius: 11
        color: root.signColour
        Text {
            id: label
            anchors.centerIn: parent
            text: root.sign
            textFormat: Text.PlainText
            color: "white"
            font.pixelSize: 11
            font.family: "Segoe UI"
        }
    }
}
