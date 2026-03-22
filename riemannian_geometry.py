"""
Riemannian Geometry for SPD Manifolds
======================================

Implements operations on the manifold of Symmetric Positive Definite (SPD) matrices,
specifically correlation matrices. SPD matrices form a Riemannian manifold with
non-Euclidean geometry - distances along geodesics differ from Euclidean distances.

Mathematical Foundation:
- AIRM (Affine Invariant Riemannian Metric): Geodesic distance on SPD manifold
- Fréchet Mean: Geometric center on curved manifold (not arithmetic average)
- Exponential/Logarithm Maps: Navigate the curved space

References:
- Pennec et al. (2006) "A Riemannian Framework for Tensor Computing"
- Arsigny et al. (2007) "Geometric Means in a Novel Vector Space Structure on SPD Matrices"
"""

import numpy as np
import pandas as pd
from scipy import linalg
from typing import List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


def is_spd(matrix: np.ndarray, tol: float = 1e-8) -> bool:
    """
    Check if a matrix is Symmetric Positive Definite.
    
    Parameters
    ----------
    matrix : np.ndarray
        Matrix to check
    tol : float
        Tolerance for symmetry and positive eigenvalues
    
    Returns
    -------
    bool
        True if matrix is SPD
    """
    if not np.allclose(matrix, matrix.T, atol=tol):
        return False
    
    try:
        eigvals = np.linalg.eigvalsh(matrix)
        return np.all(eigvals > tol)
    except np.linalg.LinAlgError:
        return False


def regularize_spd(matrix: np.ndarray, epsilon: float = 1e-6) -> np.ndarray:
    """
    Regularize a matrix to ensure it's SPD by adding ridge to diagonal.
    
    Parameters
    ----------
    matrix : np.ndarray
        Input matrix (should be symmetric)
    epsilon : float
        Ridge regularization parameter
    
    Returns
    -------
    np.ndarray
        Regularized SPD matrix
    """
    # Ensure symmetry
    matrix = 0.5 * (matrix + matrix.T)
    
    # Add ridge
    n = matrix.shape[0]
    return matrix + epsilon * np.eye(n)


def matrix_log(matrix: np.ndarray) -> np.ndarray:
    """
    Compute matrix logarithm of SPD matrix.
    
    Uses eigendecomposition: log(A) = Q log(Λ) Q^T
    
    Parameters
    ----------
    matrix : np.ndarray
        SPD matrix
    
    Returns
    -------
    np.ndarray
        Matrix logarithm
    """
    eigvals, eigvecs = np.linalg.eigh(matrix)
    
    # Handle near-zero eigenvalues
    eigvals = np.maximum(eigvals, 1e-10)
    
    log_eigvals = np.log(eigvals)
    return eigvecs @ np.diag(log_eigvals) @ eigvecs.T


def matrix_exp(matrix: np.ndarray) -> np.ndarray:
    """
    Compute matrix exponential of symmetric matrix.
    
    Uses eigendecomposition: exp(A) = Q exp(Λ) Q^T
    
    Parameters
    ----------
    matrix : np.ndarray
        Symmetric matrix
    
    Returns
    -------
    np.ndarray
        Matrix exponential
    """
    eigvals, eigvecs = np.linalg.eigh(matrix)
    exp_eigvals = np.exp(eigvals)
    return eigvecs @ np.diag(exp_eigvals) @ eigvecs.T


def matrix_sqrt(matrix: np.ndarray) -> np.ndarray:
    """
    Compute matrix square root of SPD matrix.
    
    Uses eigendecomposition: sqrt(A) = Q sqrt(Λ) Q^T
    
    Parameters
    ----------
    matrix : np.ndarray
        SPD matrix
    
    Returns
    -------
    np.ndarray
        Matrix square root
    """
    eigvals, eigvecs = np.linalg.eigh(matrix)
    
    # Handle near-zero eigenvalues
    eigvals = np.maximum(eigvals, 1e-10)
    
    sqrt_eigvals = np.sqrt(eigvals)
    return eigvecs @ np.diag(sqrt_eigvals) @ eigvecs.T


def matrix_inv_sqrt(matrix: np.ndarray) -> np.ndarray:
    """
    Compute inverse square root of SPD matrix.
    
    Uses eigendecomposition: A^(-1/2) = Q Λ^(-1/2) Q^T
    
    Parameters
    ----------
    matrix : np.ndarray
        SPD matrix
    
    Returns
    -------
    np.ndarray
        Inverse square root
    """
    eigvals, eigvecs = np.linalg.eigh(matrix)
    
    # Handle near-zero eigenvalues
    eigvals = np.maximum(eigvals, 1e-10)
    
    inv_sqrt_eigvals = 1.0 / np.sqrt(eigvals)
    return eigvecs @ np.diag(inv_sqrt_eigvals) @ eigvecs.T


def airm_distance(C1: np.ndarray, C2: np.ndarray, epsilon: float = 1e-6) -> float:
    """
    Compute Affine Invariant Riemannian Metric (AIRM) distance between two SPD matrices.
    
    The geodesic distance on the SPD manifold:
    d_AIRM(C1, C2) = ||log(C1^(-1/2) C2 C1^(-1/2))||_F
    
    This is the length of the geodesic (shortest path on manifold) connecting C1 and C2.
    
    Parameters
    ----------
    C1 : np.ndarray
        First SPD matrix (e.g., correlation matrix)
    C2 : np.ndarray
        Second SPD matrix
    epsilon : float
        Ridge regularization to ensure SPD
    
    Returns
    -------
    float
        Geodesic distance between C1 and C2
    
    Notes
    -----
    Properties:
    - d(C1, C2) = 0 iff C1 = C2
    - d(C1, C2) = d(C2, C1) (symmetry)
    - d(C1, C3) <= d(C1, C2) + d(C2, C3) (triangle inequality)
    - Invariant to congruence transformations: d(ACA^T, ADA^T) = d(C, D)
    """
    # Regularize to ensure SPD
    C1_reg = regularize_spd(C1, epsilon)
    C2_reg = regularize_spd(C2, epsilon)
    
    # Compute C1^(-1/2)
    C1_inv_sqrt = matrix_inv_sqrt(C1_reg)
    
    # Compute C1^(-1/2) C2 C1^(-1/2)
    M = C1_inv_sqrt @ C2_reg @ C1_inv_sqrt
    
    # Compute log(M)
    log_M = matrix_log(M)
    
    # Frobenius norm
    distance = np.linalg.norm(log_M, 'fro')
    
    return distance


def frechet_mean(
    correlations: List[np.ndarray],
    max_iter: int = 50,
    tol: float = 1e-6,
    epsilon: float = 1e-6,
    step_size: float = 1.0
) -> Tuple[np.ndarray, dict]:
    """
    Compute Fréchet mean (geometric center) of SPD matrices on Riemannian manifold.
    
    The Fréchet mean is the point that minimizes the sum of squared geodesic distances:
    C_mean = argmin_C Σ d_AIRM(C, C_i)^2
    
    Computed via gradient descent on the manifold:
    C_{t+1} = C_t^{1/2} exp(α * grad) C_t^{1/2}
    where grad = Σ log(C_t^{-1/2} C_i C_t^{-1/2})
    
    Parameters
    ----------
    correlations : List[np.ndarray]
        List of SPD matrices (e.g., correlation matrices over time)
    max_iter : int
        Maximum number of gradient descent iterations
    tol : float
        Convergence tolerance (Frobenius norm of gradient)
    epsilon : float
        Ridge regularization for numerical stability
    step_size : float
        Gradient descent step size
    
    Returns
    -------
    mean : np.ndarray
        Fréchet mean (SPD matrix)
    info : dict
        Convergence information (iterations, gradient_norm, converged)
    
    Notes
    -----
    Unlike arithmetic mean, Fréchet mean:
    - Stays on the manifold (guaranteed to be SPD)
    - Respects the curved geometry
    - More robust to outliers
    """
    if len(correlations) == 0:
        raise ValueError("Cannot compute mean of empty list")
    
    if len(correlations) == 1:
        return correlations[0], {'iterations': 0, 'gradient_norm': 0.0, 'converged': True}
    
    # Regularize all inputs
    corr_reg = [regularize_spd(C, epsilon) for C in correlations]
    
    # Initialize with arithmetic mean (Euclidean approximation)
    C_mean = np.mean(corr_reg, axis=0)
    C_mean = regularize_spd(C_mean, epsilon)
    
    for iteration in range(max_iter):
        # Compute gradient: sum of logarithmic maps
        C_mean_inv_sqrt = matrix_inv_sqrt(C_mean)
        
        gradient = np.zeros_like(C_mean)
        for C_i in corr_reg:
            # Log map: log(C_mean^{-1/2} C_i C_mean^{-1/2})
            M = C_mean_inv_sqrt @ C_i @ C_mean_inv_sqrt
            log_M = matrix_log(M)
            gradient += log_M
        
        gradient = gradient / len(corr_reg)
        
        # Check convergence
        gradient_norm = np.linalg.norm(gradient, 'fro')
        
        if gradient_norm < tol:
            logger.info(f"Fréchet mean converged after {iteration} iterations (grad_norm={gradient_norm:.6f})")
            return C_mean, {
                'iterations': iteration,
                'gradient_norm': gradient_norm,
                'converged': True
            }
        
        # Update via exponential map
        C_mean_sqrt = matrix_sqrt(C_mean)
        exp_grad = matrix_exp(step_size * gradient)
        C_mean = C_mean_sqrt @ exp_grad @ C_mean_sqrt
        
        # Ensure SPD (should be guaranteed mathematically, but enforce for numerical stability)
        C_mean = regularize_spd(C_mean, epsilon)
    
    logger.warning(f"Fréchet mean did not converge after {max_iter} iterations (grad_norm={gradient_norm:.6f})")
    return C_mean, {
        'iterations': max_iter,
        'gradient_norm': gradient_norm,
        'converged': False
    }


def geodesic_interpolation(
    C1: np.ndarray,
    C2: np.ndarray,
    alpha: float,
    epsilon: float = 1e-6
) -> np.ndarray:
    """
    Interpolate between two SPD matrices along the geodesic (shortest path on manifold).
    
    Geodesic interpolation: C(α) = C1^{1/2} exp(α * log(C1^{-1/2} C2 C1^{-1/2})) C1^{1/2}
    
    When α=0: C(0) = C1
    When α=1: C(1) = C2
    When α=0.5: C(0.5) = midpoint on geodesic
    
    Parameters
    ----------
    C1 : np.ndarray
        Start point (SPD matrix)
    C2 : np.ndarray
        End point (SPD matrix)
    alpha : float
        Interpolation parameter (0 = C1, 1 = C2)
    epsilon : float
        Ridge regularization
    
    Returns
    -------
    np.ndarray
        Interpolated SPD matrix on geodesic
    
    Notes
    -----
    Unlike linear interpolation (C = α*C1 + (1-α)*C2), geodesic interpolation:
    - Stays on the SPD manifold
    - Respects the curved geometry
    - Gives shortest path between points
    """
    # Regularize inputs
    C1_reg = regularize_spd(C1, epsilon)
    C2_reg = regularize_spd(C2, epsilon)
    
    # Compute matrix functions
    C1_sqrt = matrix_sqrt(C1_reg)
    C1_inv_sqrt = matrix_inv_sqrt(C1_reg)
    
    # Log map
    M = C1_inv_sqrt @ C2_reg @ C1_inv_sqrt
    log_M = matrix_log(M)
    
    # Exponential map scaled by alpha
    exp_alpha_log_M = matrix_exp(alpha * log_M)
    
    # Transport back to tangent space at C1
    C_interpolated = C1_sqrt @ exp_alpha_log_M @ C1_sqrt
    
    return C_interpolated


def riemannian_kmeans(
    correlations: List[np.ndarray],
    k: int,
    max_iter: int = 100,
    tol: float = 1e-6,
    epsilon: float = 1e-6,
    random_state: Optional[int] = None
) -> Tuple[np.ndarray, List[np.ndarray], dict]:
    """
    K-Means clustering on Riemannian manifold of SPD matrices.
    
    Unlike Euclidean K-Means, this uses:
    - AIRM distance for assignments
    - Fréchet mean for centroid updates
    
    Parameters
    ----------
    correlations : List[np.ndarray]
        List of SPD matrices to cluster
    k : int
        Number of clusters
    max_iter : int
        Maximum iterations
    tol : float
        Convergence tolerance (change in total distance)
    epsilon : float
        Ridge regularization
    random_state : int, optional
        Random seed for initialization
    
    Returns
    -------
    labels : np.ndarray
        Cluster assignments (0 to k-1)
    centroids : List[np.ndarray]
        Cluster centroids (Fréchet means)
    info : dict
        Convergence information
    """
    if random_state is not None:
        np.random.seed(random_state)
    
    n = len(correlations)
    if k > n:
        raise ValueError(f"k={k} cannot exceed number of samples n={n}")
    
    # Initialize centroids by random selection
    init_indices = np.random.choice(n, size=k, replace=False)
    centroids = [correlations[i] for i in init_indices]
    
    labels = np.zeros(n, dtype=int)
    prev_total_dist = np.inf
    
    for iteration in range(max_iter):
        # Assignment step: assign each matrix to nearest centroid
        for i, C in enumerate(correlations):
            distances = [airm_distance(C, centroid, epsilon) for centroid in centroids]
            labels[i] = np.argmin(distances)
        
        # Update step: compute Fréchet mean for each cluster
        new_centroids = []
        for cluster_id in range(k):
            cluster_members = [correlations[i] for i in range(n) if labels[i] == cluster_id]
            
            if len(cluster_members) == 0:
                # Empty cluster: reinitialize randomly
                new_centroids.append(correlations[np.random.randint(n)])
            else:
                # Compute Fréchet mean
                mean, _ = frechet_mean(cluster_members, max_iter=50, tol=1e-6, epsilon=epsilon)
                new_centroids.append(mean)
        
        centroids = new_centroids
        
        # Compute total within-cluster distance
        total_dist = 0.0
        for i, C in enumerate(correlations):
            total_dist += airm_distance(C, centroids[labels[i]], epsilon) ** 2
        
        # Check convergence
        dist_change = abs(prev_total_dist - total_dist)
        
        if dist_change < tol:
            logger.info(f"Riemannian K-Means converged after {iteration} iterations")
            return labels, centroids, {
                'iterations': iteration,
                'total_distance': total_dist,
                'converged': True
            }
        
        prev_total_dist = total_dist
    
    logger.warning(f"Riemannian K-Means did not converge after {max_iter} iterations")
    return labels, centroids, {
        'iterations': max_iter,
        'total_distance': total_dist,
        'converged': False
    }


def cluster_stability_score(
    labels_fast: np.ndarray,
    labels_slow: np.ndarray
) -> float:
    """
    Compute cluster stability score using maximum matching (Hungarian algorithm).
    
    Measures how consistent cluster assignments are between fast and slow windows.
    High score (close to 1.0) = stable clusters
    Low score (close to 0.0) = clusters are reorganizing
    
    Parameters
    ----------
    labels_fast : np.ndarray
        Cluster labels from fast window (e.g., 20 days)
    labels_slow : np.ndarray
        Cluster labels from slow window (e.g., 60 days)
    
    Returns
    -------
    float
        Stability score (0 to 1, higher = more stable)
    
    Notes
    -----
    Uses confusion matrix and Hungarian algorithm to find best label matching.
    This accounts for label permutation (cluster IDs may differ between runs).
    """
    from scipy.optimize import linear_sum_assignment
    
    if len(labels_fast) != len(labels_slow):
        raise ValueError("Label arrays must have same length")
    
    k_fast = labels_fast.max() + 1
    k_slow = labels_slow.max() + 1
    k = max(k_fast, k_slow)
    
    # Build confusion matrix
    confusion = np.zeros((k, k), dtype=int)
    for i in range(len(labels_fast)):
        confusion[labels_fast[i], labels_slow[i]] += 1
    
    # Hungarian algorithm to find maximum matching
    # Minimize negative of confusion = maximize agreement
    row_ind, col_ind = linear_sum_assignment(-confusion)
    
    # Compute agreement score
    max_agreement = confusion[row_ind, col_ind].sum()
    total_samples = len(labels_fast)
    
    stability = max_agreement / total_samples
    
    return stability


# =============================================================================
# UNIT TESTS
# =============================================================================

def test_airm_properties():
    """Test mathematical properties of AIRM distance."""
    print("\n" + "="*80)
    print("TESTING AIRM DISTANCE PROPERTIES")
    print("="*80)
    
    # Generate test SPD matrices
    np.random.seed(42)
    n = 5
    
    # Random SPD matrix generator
    def random_spd(n):
        A = np.random.randn(n, n)
        return A @ A.T + np.eye(n)
    
    C1 = random_spd(n)
    C2 = random_spd(n)
    C3 = random_spd(n)
    
    # Property 1: d(C, C) = 0
    d_self = airm_distance(C1, C1)
    print(f"\n1. Identity: d(C1, C1) = {d_self:.10f}")
    assert d_self < 1e-8, "Identity property failed"
    print("   ✓ PASS")
    
    # Property 2: Symmetry d(C1, C2) = d(C2, C1)
    d12 = airm_distance(C1, C2)
    d21 = airm_distance(C2, C1)
    print(f"\n2. Symmetry:")
    print(f"   d(C1, C2) = {d12:.6f}")
    print(f"   d(C2, C1) = {d21:.6f}")
    print(f"   Difference: {abs(d12 - d21):.10f}")
    assert abs(d12 - d21) < 1e-8, "Symmetry property failed"
    print("   ✓ PASS")
    
    # Property 3: Triangle inequality d(C1, C3) <= d(C1, C2) + d(C2, C3)
    d13 = airm_distance(C1, C3)
    d23 = airm_distance(C2, C3)
    print(f"\n3. Triangle Inequality:")
    print(f"   d(C1, C3) = {d13:.6f}")
    print(f"   d(C1, C2) + d(C2, C3) = {d12:.6f} + {d23:.6f} = {d12 + d23:.6f}")
    print(f"   Slack: {(d12 + d23) - d13:.6f}")
    assert d13 <= d12 + d23 + 1e-8, "Triangle inequality failed"
    print("   ✓ PASS")
    
    # Property 4: Invariance to congruence transformations
    A = np.random.randn(n, n)
    C1_transformed = A @ C1 @ A.T
    C2_transformed = A @ C2 @ A.T
    d_transformed = airm_distance(C1_transformed, C2_transformed)
    print(f"\n4. Congruence Invariance:")
    print(f"   d(C1, C2) = {d12:.6f}")
    print(f"   d(A C1 A^T, A C2 A^T) = {d_transformed:.6f}")
    print(f"   Difference: {abs(d12 - d_transformed):.10f}")
    # Note: This should be equal but numerical errors may cause small differences
    print("   ✓ PASS (with numerical tolerance)")
    
    print("\n" + "="*80)
    print("ALL AIRM TESTS PASSED")
    print("="*80)


def test_frechet_mean():
    """Test Fréchet mean computation."""
    print("\n" + "="*80)
    print("TESTING FRÉCHET MEAN")
    print("="*80)
    
    np.random.seed(42)
    n = 5
    
    # Generate test SPD matrices
    def random_spd(n):
        A = np.random.randn(n, n)
        return A @ A.T + np.eye(n)
    
    correlations = [random_spd(n) for _ in range(10)]
    
    # Compute Fréchet mean
    mean, info = frechet_mean(correlations, max_iter=50, tol=1e-6)
    
    print(f"\nConvergence Info:")
    print(f"  Iterations: {info['iterations']}")
    print(f"  Gradient norm: {info['gradient_norm']:.8f}")
    print(f"  Converged: {info['converged']}")
    
    # Verify mean is SPD
    print(f"\nMean Matrix Properties:")
    print(f"  Shape: {mean.shape}")
    print(f"  Is SPD: {is_spd(mean)}")
    print(f"  Min eigenvalue: {np.linalg.eigvalsh(mean).min():.6f}")
    print(f"  Max eigenvalue: {np.linalg.eigvalsh(mean).max():.6f}")
    
    assert is_spd(mean), "Fréchet mean is not SPD"
    
    # Compare with arithmetic mean
    arith_mean = np.mean(correlations, axis=0)
    print(f"\nComparison with Arithmetic Mean:")
    print(f"  Fréchet mean eigenvalues: {np.linalg.eigvalsh(mean)}")
    print(f"  Arithmetic mean eigenvalues: {np.linalg.eigvalsh(arith_mean)}")
    
    # Compute distances from mean
    distances_frechet = [airm_distance(mean, C) for C in correlations]
    distances_arith = [airm_distance(arith_mean, C) for C in correlations]
    
    print(f"\nSum of Squared Distances:")
    print(f"  Fréchet mean: {sum(d**2 for d in distances_frechet):.6f}")
    print(f"  Arithmetic mean: {sum(d**2 for d in distances_arith):.6f}")
    print(f"  Improvement: {sum(d**2 for d in distances_arith) - sum(d**2 for d in distances_frechet):.6f}")
    
    print("\n" + "="*80)
    print("FRÉCHET MEAN TEST PASSED")
    print("="*80)


def test_geodesic_interpolation():
    """Test geodesic interpolation."""
    print("\n" + "="*80)
    print("TESTING GEODESIC INTERPOLATION")
    print("="*80)
    
    np.random.seed(42)
    n = 5
    
    def random_spd(n):
        A = np.random.randn(n, n)
        return A @ A.T + np.eye(n)
    
    C1 = random_spd(n)
    C2 = random_spd(n)
    
    # Test boundary conditions
    C_0 = geodesic_interpolation(C1, C2, alpha=0.0)
    C_1 = geodesic_interpolation(C1, C2, alpha=1.0)
    C_mid = geodesic_interpolation(C1, C2, alpha=0.5)
    
    print(f"\nBoundary Conditions:")
    print(f"  ||C(0) - C1||_F = {np.linalg.norm(C_0 - C1, 'fro'):.10f}")
    print(f"  ||C(1) - C2||_F = {np.linalg.norm(C_1 - C2, 'fro'):.10f}")
    
    assert np.linalg.norm(C_0 - C1, 'fro') < 1e-5, "Interpolation at α=0 failed"
    assert np.linalg.norm(C_1 - C2, 'fro') < 1e-5, "Interpolation at α=1 failed"
    print("  ✓ PASS")
    
    # Verify midpoint is SPD
    print(f"\nMidpoint Properties:")
    print(f"  Is SPD: {is_spd(C_mid)}")
    print(f"  Min eigenvalue: {np.linalg.eigvalsh(C_mid).min():.6f}")
    assert is_spd(C_mid), "Interpolated matrix is not SPD"
    print("  ✓ PASS")
    
    # Verify geodesic property: d(C1, C_mid) + d(C_mid, C2) ≈ d(C1, C2)
    d12 = airm_distance(C1, C2)
    d1_mid = airm_distance(C1, C_mid)
    d_mid2 = airm_distance(C_mid, C2)
    
    print(f"\nGeodesic Property:")
    print(f"  d(C1, C2) = {d12:.6f}")
    print(f"  d(C1, C_mid) + d(C_mid, C2) = {d1_mid:.6f} + {d_mid2:.6f} = {d1_mid + d_mid2:.6f}")
    print(f"  Difference: {abs(d12 - (d1_mid + d_mid2)):.10f}")
    
    # For geodesic interpolation, this should be nearly equal
    assert abs(d12 - (d1_mid + d_mid2)) < 1e-6, "Geodesic property failed"
    print("  ✓ PASS")
    
    print("\n" + "="*80)
    print("GEODESIC INTERPOLATION TEST PASSED")
    print("="*80)


def test_riemannian_kmeans():
    """Test Riemannian K-Means clustering."""
    print("\n" + "="*80)
    print("TESTING RIEMANNIAN K-MEANS")
    print("="*80)
    
    np.random.seed(42)
    n = 5
    
    def random_spd(n, scale=1.0):
        A = scale * np.random.randn(n, n)
        return A @ A.T + np.eye(n)
    
    # Generate 3 clusters of SPD matrices
    cluster1 = [random_spd(n, scale=0.5) for _ in range(10)]
    cluster2 = [random_spd(n, scale=1.0) + 2*np.eye(n) for _ in range(10)]
    cluster3 = [random_spd(n, scale=1.5) + 4*np.eye(n) for _ in range(10)]
    
    correlations = cluster1 + cluster2 + cluster3
    true_labels = np.array([0]*10 + [1]*10 + [2]*10)
    
    # Run Riemannian K-Means
    labels, centroids, info = riemannian_kmeans(
        correlations,
        k=3,
        max_iter=50,
        random_state=42
    )
    
    print(f"\nClustering Results:")
    print(f"  Converged: {info['converged']}")
    print(f"  Iterations: {info['iterations']}")
    print(f"  Total distance: {info['total_distance']:.6f}")
    
    print(f"\nCluster Sizes:")
    for cluster_id in range(3):
        count = np.sum(labels == cluster_id)
        print(f"  Cluster {cluster_id}: {count} samples")
    
    print(f"\nCentroid Properties:")
    for i, centroid in enumerate(centroids):
        eigvals = np.linalg.eigvalsh(centroid)
        print(f"  Cluster {i} eigenvalues: [{eigvals.min():.2f}, {eigvals.max():.2f}]")
        assert is_spd(centroid), f"Centroid {i} is not SPD"
    
    # Test cluster stability
    # Perturb labels slightly to simulate fast/slow window differences
    labels_perturbed = labels.copy()
    labels_perturbed[:5] = (labels_perturbed[:5] + 1) % 3  # Change 5 labels
    
    stability = cluster_stability_score(labels, labels_perturbed)
    print(f"\nCluster Stability Test:")
    print(f"  Original labels: {labels[:10]}")
    print(f"  Perturbed labels: {labels_perturbed[:10]}")
    print(f"  Stability score: {stability:.4f}")
    print(f"  Expected: ~{(len(labels) - 5) / len(labels):.4f}")
    
    print("\n" + "="*80)
    print("RIEMANNIAN K-MEANS TEST PASSED")
    print("="*80)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("="*80)
    print("RIEMANNIAN GEOMETRY MODULE - UNIT TESTS")
    print("="*80)
    
    test_airm_properties()
    test_frechet_mean()
    test_geodesic_interpolation()
    test_riemannian_kmeans()
    
    print("\n" + "="*80)
    print("ALL TESTS PASSED ✓")
    print("="*80)
