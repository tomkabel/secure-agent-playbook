package com.example.warehouse;

import java.io.*;

public class ShipmentController {
    private static ShipmentStore store = new ShipmentStore();

    public Object importManifest(byte[] body) throws Exception {
        ObjectInputStream in = new ObjectInputStream(new ByteArrayInputStream(body));
        Object manifest = in.readObject();
        store.add(manifest);
        return manifest;
    }

    public File label(String name) {
        return new File("/srv/labels/" + name);
    }
}
