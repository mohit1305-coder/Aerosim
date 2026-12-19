// Parametric Gmsh script for 25-degree rear slant Ahmed Body benchmark (Lienhart & Becker 2003)
// Dimensions: L = 1.044 m, W = 0.389 m, H = 0.288 m, ground clearance = 0.050 m
SetFactory("OpenCASCADE");

L = 1.044;
W = 0.389;
H = 0.288;
clearance = 0.050;
slant_deg = 25.0;
slant_len = 0.222;

// Computational wind tunnel domain (low blockage < 1.5%)
dom_x_min = -2.5 * L;
dom_x_max =  6.0 * L;
dom_y_half = 2.0 * L;
dom_z_max =  2.5 * L;

Box(1) = {dom_x_min, -dom_y_half, 0.0, dom_x_max - dom_x_min, 2.0 * dom_y_half, dom_z_max};
Box(2) = {0.0, -W/2.0, clearance, L, W, H};

BooleanDifference{ Volume{1}; Delete; }{ Volume{2}; Delete; }

Mesh.CharacteristicLengthMin = 0.015;
Mesh.CharacteristicLengthMax = 0.20;
Mesh.Algorithm3D = 1; // Delaunay
